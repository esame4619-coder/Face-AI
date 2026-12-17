"""Regression coverage for quota-aware worker failover."""
import json

import worker_pool


def test_faceswap_skips_worker_at_daily_quota_and_fails_over(monkeypatch, tmp_path):
    import asyncio

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "quota-failover.sqlite3"))
    monkeypatch.setenv(
        "WORKERS_JSON",
        json.dumps([
            {
                "name": "worker-a",
                "url": "https://worker-a.example",
                "daily_jobs": 1,
            },
            {
                "name": "worker-b",
                "url": "https://worker-b.example",
                "daily_jobs": 1,
            },
        ]),
    )
    worker_pool._cursor = 0

    # Worker A has already consumed its only daily job.
    assert worker_pool._try_reserve_job("worker-a", 1) is True

    attempted = []

    class Response:
        def __init__(self, content=b"", status_code=200):
            self.is_success = 200 <= status_code < 300
            self.status_code = status_code
            self.content = content

        def json(self):
            return {"status": "online"}

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def get(self, _url, **_kwargs):
            return Response()

        async def post(self, url, **_kwargs):
            attempted.append(url)
            return Response(content=b"worker-b-result")

    monkeypatch.setattr(
        worker_pool.httpx, "AsyncClient", lambda **_kwargs: Client()
    )

    result, worker_name = asyncio.run(
        worker_pool.dispatch_faceswap(b"source-image", b"target-image")
    )

    assert result == b"worker-b-result"
    assert worker_name == "worker-b"
    assert attempted == ["https://worker-b.example/api/faceswap"]
    assert worker_pool._used_today("worker-a") == 1
    assert worker_pool._used_today("worker-b") == 1
