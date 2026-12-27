"""Lifecycle regressions for concurrent quota reservations and manager restarts."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import worker_pool


def test_concurrent_reservations_never_exceed_daily_quota(tmp_path, monkeypatch):
    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "concurrent.sqlite3"))
    attempts = 48
    daily_limit = 7

    with ThreadPoolExecutor(max_workers=attempts) as executor:
        reservations = list(executor.map(
            lambda _index: worker_pool._try_reserve_job("shared-worker", daily_limit),
            range(attempts),
        ))

    assert sum(reservations) == daily_limit
    assert worker_pool._used_today("shared-worker") == daily_limit


def test_registry_and_daily_usage_survive_manager_process_restart(tmp_path):
    database = tmp_path / "persistent-manager.sqlite3"
    env = os.environ.copy()
    env["POOL_DB_PATH"] = str(database)
    env["WORKER_REGISTRATION_TOKEN"] = "test-registration-token"
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])

    first_process = """
import worker_pool
import worker_registry
worker_registry.register_worker({
    "name": "persistent-worker",
    "url": "https://persistent-worker.example",
    "daily_jobs": 9,
    "capabilities": ["faceswap-image", "voice"],
}, "test-registration-token")
assert worker_pool._try_reserve_job("persistent-worker", 9)
assert worker_pool._try_reserve_job("persistent-worker", 9)
"""
    subprocess.run(
        [sys.executable, "-c", first_process],
        check=True,
        capture_output=True,
        text=True,
        env=env,
        timeout=20,
    )

    # A fresh interpreter models the manager process starting again against
    # the same mounted SQLite file, rather than reusing module-level state.
    second_process = """
import json
import worker_pool
import worker_registry
workers = worker_registry.registered_workers("faceswap-image")
print(json.dumps({
    "worker_names": [worker["name"] for worker in workers],
    "used_today": worker_pool._used_today("persistent-worker"),
}))
"""
    result = subprocess.run(
        [sys.executable, "-c", second_process],
        check=True,
        capture_output=True,
        text=True,
        env=env,
        timeout=20,
    )
    persisted = json.loads(result.stdout.strip())
    assert persisted == {
        "worker_names": ["persistent-worker"],
        "used_today": 2,
    }


def test_empty_pool_reports_zero_workers_and_dispatch_fails_cleanly(monkeypatch, tmp_path):
    import asyncio
    import pytest

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "empty-pool.sqlite3"))
    monkeypatch.delenv("WORKERS_JSON", raising=False)

    class EmptyClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

    monkeypatch.setattr(
        worker_pool.httpx,
        "AsyncClient",
        lambda **_kwargs: EmptyClient(),
    )

    status = asyncio.run(worker_pool.pool_status())
    assert status["configured"] == 0
    assert status["active_scheduled"] == 0
    assert status["healthy_active"] == 0
    assert status["ready_active"] == 0
    assert status["coverage_gap"] is True
    assert status["workers"] == []

    with pytest.raises(RuntimeError, match="No remote workers are configured"):
        asyncio.run(worker_pool.dispatch_faceswap(b"source", b"target"))
