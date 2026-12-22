import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import worker_registry


def configure_registry(tmp_path, monkeypatch):
    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "registry.sqlite3"))
    monkeypatch.setenv("WORKER_REGISTRATION_TOKEN", "registration-secret")


def test_worker_auth_returns_only_registered_capabilities(tmp_path, monkeypatch):
    configure_registry(tmp_path, monkeypatch)
    worker_registry.register_worker({
        "name": "voice-worker-1",
        "url": "https://voice.example.org",
        "api_key": "worker-secret",
        "daily_jobs": 5,
        "capabilities": ["voice"],
    }, "registration-secret")

    assert worker_registry.authenticate_worker("voice-worker-1", "worker-secret") == ["voice"]
    with pytest.raises(PermissionError):
        worker_registry.authenticate_worker("voice-worker-1", "wrong-secret")
    with pytest.raises(PermissionError):
        worker_registry.authenticate_worker("unknown-worker", "worker-secret")


def test_worker_registration_secret_is_mandatory(tmp_path, monkeypatch):
    configure_registry(tmp_path, monkeypatch)
    with pytest.raises(PermissionError):
        worker_registry.register_worker({
            "name": "voice-worker-1",
            "url": "https://voice.example.org",
            "api_key": "worker-secret",
            "daily_jobs": 5,
            "capabilities": ["voice"],
        }, "wrong-registration-secret")
