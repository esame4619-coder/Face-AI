import asyncio
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import worker_pool


def _setup_voice_worker(monkeypatch, tmp_path, status_code, body, media_type="audio/wav"):
    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "voice-quota.sqlite3"))
    worker = {
        "name": "voice-worker",
        "url": "https://voice.example",
        "api_key": "",
        "daily_jobs": 1,
        "rotation": {},
        "capabilities": ["voice"],
    }
    monkeypatch.setattr(worker_pool, "_workers", lambda _capability=None: [worker])
    monkeypatch.setattr(
        worker_pool,
        "scheduled_workers",
        lambda workers: (workers, [], [], []),
    )

    class Response:
        def __init__(self, status, content=b"", content_type="application/json"):
            self.status_code = status
            self.is_success = 200 <= status < 300
            self.content = content
            self.headers = {"content-type": content_type}

        def json(self):
            return {"status": "online"}

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, **kwargs):
            return Response(200)

        async def post(self, url, **kwargs):
            return Response(status_code, body, media_type)

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())


def test_failed_voice_generation_refunds_daily_quota(monkeypatch, tmp_path):
    _setup_voice_worker(monkeypatch, tmp_path, 503, b"worker error")
    with __import__("pytest").raises(RuntimeError, match="No voice worker"):
        asyncio.run(
            worker_pool.dispatch_chatterbox(b"sample", "sample.wav", "audio/wav", {"text": "hello"})
        )
    assert worker_pool._used_today("voice-worker") == 0


def test_successful_voice_generation_keeps_daily_quota(monkeypatch, tmp_path):
    _setup_voice_worker(monkeypatch, tmp_path, 200, b"generated audio")
    audio, name, media_type = asyncio.run(
        worker_pool.dispatch_chatterbox(b"sample", "sample.wav", "audio/wav", {"text": "hello"})
    )
    assert audio == b"generated audio"
    assert name == "voice-worker"
    assert media_type == "audio/wav"
    assert worker_pool._used_today("voice-worker") == 1
