import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import worker_pool
import worker_registry


class FakeResponse:
    def __init__(self, status=200, content=b"", payload=None, headers=None):
        self.status_code = status
        self.is_success = 200 <= status < 300
        self.content = content
        self._payload = payload or {}
        self.headers = headers or {"content-type": "audio/wav"}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if not self.is_success:
            import httpx
            raise httpx.HTTPStatusError("failed", request=None, response=None)


def setup_workers(monkeypatch, tmp_path, caps):
    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "audio-workers.sqlite3"))
    monkeypatch.setenv("WORKER_REGISTRATION_TOKEN", "audio-registry-secret")
    monkeypatch.delenv("WORKERS_JSON", raising=False)
    worker_pool._cursor = 0
    for name, capability, url in caps:
        worker_registry.register_worker({
            "name": name, "url": url, "daily_jobs": 2,
            "capabilities": [capability],
        }, "audio-registry-secret")


def test_dynamic_chatterbox_dispatch_fails_over_and_counts_only_attempted_workers(monkeypatch, tmp_path):
    setup_workers(monkeypatch, tmp_path, [
        ("voice-a", "voice", "https://voice-a.example"),
        ("voice-b", "voice", "https://voice-b.example"),
        ("music-only", "songs", "https://music.example"),
    ])
    attempted = []

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs): return FakeResponse(payload={"status": "online"})
        async def post(self, url, **kwargs):
            attempted.append(url)
            if "voice-a" in url:
                return FakeResponse(status=503)
            return FakeResponse(content=b"voice-bytes")

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    result, name, media = asyncio.run(worker_pool.dispatch_chatterbox(
        b"reference", "ref.wav", "audio/wav", {"text": "hello", "language_id": "ar"}
    ))
    assert result == b"voice-bytes"
    assert name == "voice-b"
    assert media == "audio/wav"
    assert attempted == ["https://voice-a.example/generate", "https://voice-b.example/generate"]
    assert worker_pool._used_today("voice-a") == 0  # failed attempts are refunded
    assert worker_pool._used_today("voice-b") == 1
    assert worker_pool._used_today("music-only") == 0


def test_dynamic_ace_step_uses_same_worker_for_submit_poll_and_download(monkeypatch, tmp_path):
    setup_workers(monkeypatch, tmp_path, [
        ("song-worker", "songs", "https://songs.example"),
        ("voice-only", "voice", "https://voice.example"),
    ])
    calls = []

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs):
            calls.append(("GET", url))
            if url.endswith("/health"):
                return FakeResponse(payload={"status": "online"})
            return FakeResponse(content=b"mp3-bytes", headers={"content-type": "audio/mpeg"})
        async def post(self, url, **kwargs):
            calls.append(("POST", url))
            if url.endswith("/release_task"):
                return FakeResponse(payload={"data": {"task_id": "task-1"}})
            return FakeResponse(payload={"data": [{
                "status": 1, "result": json.dumps([{"file": "/v1/audio/song.mp3"}])
            }]})

    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    monkeypatch.setattr(worker_pool.asyncio, "sleep", no_sleep)
    audio, name = asyncio.run(worker_pool.dispatch_ace_step({"prompt": "test", "audio_duration": 10}))
    assert audio == b"mp3-bytes"
    assert name == "song-worker"
    assert calls == [
        ("GET", "https://songs.example/health"),
        ("POST", "https://songs.example/release_task"),
        ("POST", "https://songs.example/query_result"),
        ("GET", "https://songs.example/v1/audio/song.mp3"),
    ]
    assert worker_pool._used_today("song-worker") == 1
    assert worker_pool._used_today("voice-only") == 0


def test_audio_dispatch_refuses_unsafe_ace_step_download_url(monkeypatch, tmp_path):
    setup_workers(monkeypatch, tmp_path, [("song-worker", "songs", "https://songs.example")])

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs): return FakeResponse(payload={"status": "online"})
        async def post(self, url, **kwargs):
            if url.endswith("/release_task"):
                return FakeResponse(payload={"data": {"task_id": "task-1"}})
            return FakeResponse(payload={"data": [{
                "status": 1, "result": json.dumps([{"file": "https://evil.example/steal.mp3"}])
            }]})

    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    monkeypatch.setattr(worker_pool.asyncio, "sleep", no_sleep)
    import pytest
    with pytest.raises(RuntimeError, match="No music worker"):
        asyncio.run(worker_pool.dispatch_ace_step({"prompt": "test"}))
    assert worker_pool._used_today("song-worker") == 0


def test_ace_step_failed_task_refunds_reserved_quota(monkeypatch, tmp_path):
    setup_workers(monkeypatch, tmp_path, [("song-worker", "songs", "https://songs.example")])

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs):
            return FakeResponse(payload={"status": "online"})
        async def post(self, url, **kwargs):
            if url.endswith("/release_task"):
                return FakeResponse(payload={"data": {"task_id": "task-failed"}})
            return FakeResponse(payload={"data": [{"status": 2, "result": "[]"}]})

    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    monkeypatch.setattr(worker_pool.asyncio, "sleep", no_sleep)
    import pytest
    with pytest.raises(RuntimeError, match="No music worker"):
        asyncio.run(worker_pool.dispatch_ace_step({"prompt": "will-fail"}))
    assert worker_pool._used_today("song-worker") == 0


def test_legacy_static_facefusion_workers_are_not_misrouted_to_audio(monkeypatch, tmp_path):
    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "legacy-workers.sqlite3"))
    monkeypatch.setenv("WORKERS_JSON", json.dumps([{
        "name": "legacy-facefusion", "url": "https://facefusion.example",
        "api_key": "secret", "daily_jobs": 7,
    }]))
    monkeypatch.delenv("POOL_DB_PATH", raising=False)
    assert worker_pool._workers("faceswap-image")[0]["name"] == "legacy-facefusion"
    assert worker_pool._workers("enhance")[0]["name"] == "legacy-facefusion"
    assert worker_pool._workers("voice") == []
    assert worker_pool._workers("songs") == []


def test_voice_dispatch_returns_clear_error_when_all_workers_outside_rotation(monkeypatch, tmp_path):
    setup_workers(monkeypatch, tmp_path, [
        ("voice-scheduled-off", "voice", "https://voice-off.example"),
    ])
    from rotation_policy import scheduled_workers as original
    monkeypatch.setattr(worker_pool, "scheduled_workers", lambda workers: ([], workers, [], []))
    import pytest
    with pytest.raises(RuntimeError, match="active rotation window"):
        asyncio.run(worker_pool.dispatch_chatterbox(
            b"reference", "ref.wav", "audio/wav", {"text": "hello", "language_id": "ar"}
        ))


def test_ace_step_dynamic_dispatch_fails_over_to_next_music_worker(monkeypatch, tmp_path):
    setup_workers(monkeypatch, tmp_path, [
        ("song-a", "songs", "https://song-a.example"),
        ("song-b", "songs", "https://song-b.example"),
    ])
    submitted_hosts = []

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs):
            if url.endswith("/health"):
                return FakeResponse(payload={"status": "online"})
            return FakeResponse(content=b"music-from-b", headers={"content-type": "audio/mpeg"})
        async def post(self, url, **kwargs):
            if url.endswith("/release_task"):
                submitted_hosts.append(url)
                if "song-a" in url:
                    return FakeResponse(status=503)
                return FakeResponse(payload={"data": {"task_id": "task-b"}})
            return FakeResponse(payload={"data": [{
                "status": 1, "result": json.dumps([{"file": "/audio/result.mp3"}])
            }]})

    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    monkeypatch.setattr(worker_pool.asyncio, "sleep", no_sleep)
    audio, name = asyncio.run(worker_pool.dispatch_ace_step({"prompt": "test"}))
    assert audio == b"music-from-b"
    assert name == "song-b"
    assert submitted_hosts == [
        "https://song-a.example/release_task",
        "https://song-b.example/release_task",
    ]
    assert worker_pool._used_today("song-a") == 0  # failed submit is refunded
    assert worker_pool._used_today("song-b") == 1  # successful audio remains charged



def test_dynamic_chatterbox_fails_over_after_transport_exception_and_refunds_quota(monkeypatch, tmp_path):
    """A disconnected voice worker must not consume quota or block the next worker."""
    setup_workers(monkeypatch, tmp_path, [
        ("voice-a", "voice", "https://voice-a.example"),
        ("voice-b", "voice", "https://voice-b.example"),
    ])
    attempted = []

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs):
            return FakeResponse(payload={"status": "online"})
        async def post(self, url, **kwargs):
            attempted.append(url)
            if "voice-a" in url:
                raise worker_pool.httpx.ConnectError("worker connection refused")
            return FakeResponse(content=b"voice-from-worker-b")

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    audio, name, media = asyncio.run(worker_pool.dispatch_chatterbox(
        b"reference", "ref.wav", "audio/wav", {"text": "hello", "language_id": "ar"}
    ))

    assert audio == b"voice-from-worker-b"
    assert name == "voice-b"
    assert media == "audio/wav"
    assert attempted == [
        "https://voice-a.example/generate",
        "https://voice-b.example/generate",
    ]
    assert worker_pool._used_today("voice-a") == 0
    assert worker_pool._used_today("voice-b") == 1



def test_ace_step_fails_over_when_poll_connection_drops(monkeypatch, tmp_path):
    """A worker lost during polling must be refunded before trying the next worker."""
    setup_workers(monkeypatch, tmp_path, [
        ("song-a", "songs", "https://song-a.example"),
        ("song-b", "songs", "https://song-b.example"),
    ])
    submitted = []

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs):
            if url.endswith("/health"):
                return FakeResponse(payload={"status": "online"})
            return FakeResponse(content=b"song-from-b", headers={"content-type": "audio/mpeg"})
        async def post(self, url, **kwargs):
            if url.endswith("/release_task"):
                submitted.append(url)
                return FakeResponse(payload={"data": {"task_id": "task-a" if "song-a" in url else "task-b"}})
            if "song-a" in url:
                raise worker_pool.httpx.ConnectError("poll connection dropped")
            return FakeResponse(payload={"data": [{
                "status": 1, "result": json.dumps([{"file": "/audio/result.mp3"}])
            }]})

    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    monkeypatch.setattr(worker_pool.asyncio, "sleep", no_sleep)
    audio, name = asyncio.run(worker_pool.dispatch_ace_step({"prompt": "test"}))

    assert audio == b"song-from-b"
    assert name == "song-b"
    assert submitted == [
        "https://song-a.example/release_task",
        "https://song-b.example/release_task",
    ]
    assert worker_pool._used_today("song-a") == 0
    assert worker_pool._used_today("song-b") == 1
