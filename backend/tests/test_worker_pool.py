import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import worker_pool


def test_worker_config_requires_valid_http_worker(monkeypatch):
    monkeypatch.setenv("WORKERS_JSON", json.dumps([
        {"name": "worker-a", "url": "https://worker-a.example", "daily_jobs": 12},
        {"name": "bad-scheme", "url": "ftp://worker.example"},
        {"name": "missing-url"},
    ]))
    workers = worker_pool._workers()
    assert len(workers) == 1
    assert workers[0]["name"] == "worker-a"
    assert workers[0]["daily_jobs"] == 12


def test_worker_config_skips_malformed_daily_quota_without_breaking_pool(monkeypatch):
    monkeypatch.setenv("WORKERS_JSON", json.dumps([
        {"name": "broken-quota", "url": "https://broken.example", "daily_jobs": "many"},
        {"name": "valid-worker", "url": "https://valid.example", "daily_jobs": 4},
    ]))
    workers = worker_pool._workers()
    assert [worker["name"] for worker in workers] == ["valid-worker"]
    assert workers[0]["daily_jobs"] == 4


def test_worker_config_empty_means_no_remote_workers(monkeypatch):
    monkeypatch.delenv("WORKERS_JSON", raising=False)
    assert worker_pool._workers() == []


def test_worker_usage_is_counted_per_utc_day_and_worker(tmp_path, monkeypatch):
    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "usage.sqlite3"))
    assert worker_pool._used_today("worker-a") == 0
    assert worker_pool._try_reserve_job("worker-a", 2) is True
    assert worker_pool._try_reserve_job("worker-a", 2) is True
    assert worker_pool._try_reserve_job("worker-a", 2) is False
    assert worker_pool._try_reserve_job("worker-b", 2) is True
    assert worker_pool._used_today("worker-a") == 2
    assert worker_pool._used_today("worker-b") == 1


def test_dispatch_fails_over_to_next_healthy_worker(monkeypatch, tmp_path):
    import asyncio

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "usage.sqlite3"))
    monkeypatch.setenv("WORKERS_JSON", json.dumps([
        {"name": "worker-a", "url": "https://worker-a.example", "daily_jobs": 5},
        {"name": "worker-b", "url": "https://worker-b.example", "daily_jobs": 5},
    ]))
    worker_pool._cursor = 0
    attempted = []

    class FakeResponse:
        def __init__(self, status_code, content=b"", payload=None):
            self.status_code = status_code
            self.content = content
            self.is_success = 200 <= status_code < 300
            self._payload = payload or {}

        def json(self):
            return self._payload

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, **kwargs):
            return FakeResponse(200, payload={"status": "online"})

        async def post(self, url, **kwargs):
            attempted.append(url)
            if "worker-a" in url:
                return FakeResponse(503)
            return FakeResponse(200, content=b"processed-image")

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: FakeClient())

    result, worker_name = asyncio.run(
        worker_pool.dispatch_faceswap(b"source", b"target")
    )

    assert result == b"processed-image"
    assert worker_name == "worker-b"
    assert attempted == [
        "https://worker-a.example/api/faceswap",
        "https://worker-b.example/api/faceswap",
    ]
    assert worker_pool._used_today("worker-a") == 0  # failed image job is refunded
    assert worker_pool._used_today("worker-b") == 1


def test_private_docker_worker_urls_require_explicit_opt_in(monkeypatch):
    monkeypatch.setenv("WORKERS_JSON", json.dumps([
        {"name": "internal", "url": "http://worker-one:8000"},
        {"name": "public-http", "url": "http://example.com"},
    ]))
    monkeypatch.delenv("ALLOW_INSECURE_WORKER_URLS", raising=False)
    assert worker_pool._workers() == []

    monkeypatch.setenv("ALLOW_INSECURE_WORKER_URLS", "true")
    workers = worker_pool._workers()
    assert [worker["name"] for worker in workers] == ["internal"]


def test_pool_status_reports_health_coverage_and_transition(monkeypatch, tmp_path):
    import asyncio

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "status.sqlite3"))
    monkeypatch.setenv("WORKERS_JSON", json.dumps([
        {"name": "worker-a", "url": "https://worker-a.example"}
    ]))
    monkeypatch.setenv("MIN_ACTIVE_WORKERS", "2")
    monkeypatch.setattr(worker_pool, "_used_today", lambda _name: 0)

    class Response:
        is_success = True
        def json(self): return {"status": "online"}

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs): return Response()

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    result = asyncio.run(worker_pool.pool_status())

    assert result["configured"] == 1
    assert result["active_scheduled"] == 1
    assert result["healthy_active"] == 1
    assert result["minimum_active_required"] == 2
    assert result["coverage_gap"] is True
    assert result["workers"][0]["health_state"] == "healthy"
    assert result["workers"][0]["accepting_new_jobs"] is True
    assert result["next_transition"] is None


def test_pool_status_coverage_requires_quota_ready_worker(monkeypatch, tmp_path):
    import asyncio

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "quota-status.sqlite3"))
    monkeypatch.setenv("WORKERS_JSON", json.dumps([
        {"name": "worker-a", "url": "https://worker-a.example", "daily_jobs": 1}
    ]))
    monkeypatch.setenv("MIN_ACTIVE_WORKERS", "1")
    monkeypatch.setattr(worker_pool, "_used_today", lambda _name: 1)

    class Response:
        is_success = True
        def json(self): return {"status": "online"}

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs): return Response()

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    result = asyncio.run(worker_pool.pool_status())

    assert result["healthy_active"] == 1
    assert result["ready_active"] == 0
    assert result["coverage_gap"] is True
    assert result["workers"][0]["available_by_quota"] is False


def test_dispatch_keeps_inflight_request_until_worker_responds(monkeypatch, tmp_path):
    import asyncio
    import worker_pool

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "inflight.sqlite3"))
    monkeypatch.setenv("WORKERS_JSON", json.dumps([
        {"name": "worker-a", "url": "https://worker-a.example", "daily_jobs": 5}
    ]))
    worker = worker_pool._workers()[0]
    monkeypatch.setattr(
        worker_pool, "scheduled_workers",
        lambda _workers: ([worker], [], [], [])
    )

    class Response:
        is_success = True
        status_code = 200
        content = b"completed-after-window"
        def json(self): return {"status": "online"}

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs): return Response()
        async def post(self, url, **kwargs):
            await asyncio.sleep(0.03)  # Simulate the rotation boundary passing.
            return Response()

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    result, worker_name = asyncio.run(
        worker_pool.dispatch_faceswap(b"source", b"target")
    )

    assert result == b"completed-after-window"
    assert worker_name == "worker-a"


def test_dispatch_skips_unhealthy_worker_and_hands_over(monkeypatch, tmp_path):
    import asyncio

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "handover.sqlite3"))
    monkeypatch.setenv("WORKERS_JSON", json.dumps([
        {"name": "worker-a", "url": "https://worker-a.example", "daily_jobs": 5},
        {"name": "worker-b", "url": "https://worker-b.example", "daily_jobs": 5},
    ]))
    worker_pool._cursor = 0

    class Response:
        def __init__(self, online=True, content=b""):
            self.is_success = True
            self.status_code = 200
            self.content = content
            self._online = online
        def json(self): return {"status": "online" if self._online else "offline"}

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs):
            return Response(online="worker-b" in url)
        async def post(self, url, **kwargs):
            return Response(content=b"handover-success")

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    result, name = asyncio.run(worker_pool.dispatch_faceswap(b"s", b"t"))

    assert result == b"handover-success"
    assert name == "worker-b"
    assert worker_pool._used_today("worker-a") == 0
    assert worker_pool._used_today("worker-b") == 1


def test_daily_quota_reservation_is_atomic_under_concurrency(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "concurrent-quota.sqlite3"))
    limit = 7
    with ThreadPoolExecutor(max_workers=20) as executor:
        results = list(executor.map(
            lambda _index: worker_pool._try_reserve_job("shared-worker", limit),
            range(30),
        ))

    assert sum(results) == limit
    assert worker_pool._used_today("shared-worker") == limit



def test_video_detection_dispatch_fails_over_without_spending_job_quota(monkeypatch, tmp_path):
    import asyncio

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "video-detect.sqlite3"))
    monkeypatch.setenv("WORKERS_JSON", json.dumps([
        {"name": "worker-a", "url": "https://worker-a.example", "daily_jobs": 2, "api_key": "key-a"},
        {"name": "worker-b", "url": "https://worker-b.example", "daily_jobs": 2, "api_key": "key-b"},
    ]))
    worker_pool._cursor = 0
    attempts = []

    class Response:
        def __init__(self, status_code=200, payload=None):
            self.status_code = status_code
            self.is_success = 200 <= status_code < 300
            self.content = b""
            self._payload = payload or {}
        def json(self): return self._payload

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs):
            return Response(payload={"status": "online"})
        async def post(self, url, **kwargs):
            attempts.append((url, kwargs.get("headers", {})))
            if "worker-a" in url:
                return Response(503)
            return Response(payload={"faces": [{"image": "abc"}], "reference_frame_number": 5})

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    result, name = asyncio.run(worker_pool.dispatch_video_face_detection(b"video-bytes"))

    assert name == "worker-b"
    assert result["reference_frame_number"] == 5
    assert attempts[0][1]["Authorization"] == "Bearer key-a"
    assert attempts[1][1]["Authorization"] == "Bearer key-b"
    assert worker_pool._used_today("worker-a") == 0
    # The successful worker consumes one daily job; only failed attempts are refunded.
    assert worker_pool._used_today("worker-b") == 1


def test_video_swap_dispatch_forwards_reference_selection_and_counts_one_job(monkeypatch, tmp_path):
    import asyncio

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "video-swap.sqlite3"))
    monkeypatch.setenv("WORKERS_JSON", json.dumps([
        {"name": "worker-video", "url": "https://worker-video.example", "daily_jobs": 3, "api_key": "video-key"}
    ]))
    captured = {}

    class Response:
        status_code = 200
        is_success = True
        content = b"video-result"
        def json(self): return {"status": "online"}

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs): return Response()
        async def post(self, url, **kwargs):
            captured.update(kwargs)
            return Response()

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    result, name = asyncio.run(
        worker_pool.dispatch_video_faceswap(b"face", b"video", 123, 2)
    )

    assert result == b"video-result"
    assert name == "worker-video"
    assert captured["headers"]["Authorization"] == "Bearer video-key"
    assert captured["data"] == {"reference_frame_number": "123", "reference_face_position": "2"}
    assert worker_pool._used_today("worker-video") == 1


def test_dispatch_enhance_rotates_and_counts_one_job(monkeypatch, tmp_path):
    import asyncio

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "enhance.sqlite3"))
    monkeypatch.setenv("WORKERS_JSON", json.dumps([
        {"name": "worker-a", "url": "https://worker-a.example", "api_key": "worker-secret", "daily_jobs": 3}
    ]))
    worker_pool._cursor = 0

    class Response:
        def __init__(self, status_code=200, content=b"", payload=None, headers=None):
            self.status_code = status_code
            self.is_success = 200 <= status_code < 300
            self.content = content
            self._payload = payload or {}
            self.headers = headers or {}
        def json(self): return self._payload

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *_args): return False
        async def get(self, url, **kwargs):
            assert kwargs["headers"]["Authorization"] == "Bearer worker-secret"
            return Response(payload={"status": "online"})
        async def post(self, url, **kwargs):
            assert url == "https://worker-a.example/api/enhance"
            assert kwargs["headers"]["Authorization"] == "Bearer worker-secret"
            assert kwargs["files"]["image"][1] == b"source-image"
            return Response(content=b"enhanced-image", headers={"X-Enhancement-Engine": "EDSR-x2"})

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **_kwargs: Client())
    result, worker_name, engine = asyncio.run(worker_pool.dispatch_enhance(b"source-image"))
    assert result == b"enhanced-image"
    assert worker_name == "worker-a"
    assert engine == "EDSR-x2"
    assert worker_pool._used_today("worker-a") == 1


def test_dynamic_worker_capability_routing_and_failover(monkeypatch, tmp_path):
    import asyncio
    import worker_registry

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "dynamic.sqlite3"))
    monkeypatch.setenv("WORKER_REGISTRATION_TOKEN", "registry-secret")
    monkeypatch.delenv("WORKERS_JSON", raising=False)
    worker_registry.register_worker({
        "name": "dynamic-image-a",
        "url": "https://dynamic-a.example",
        "daily_jobs": 3,
        "capabilities": ["faceswap-image"],
    }, "registry-secret")
    worker_registry.register_worker({
        "name": "dynamic-video-only",
        "url": "https://dynamic-video.example",
        "daily_jobs": 3,
        "capabilities": ["faceswap-video"],
    }, "registry-secret")

    assert [w["name"] for w in worker_pool._workers("faceswap-image")] == ["dynamic-image-a"]
    assert [w["name"] for w in worker_pool._workers("faceswap-video")] == ["dynamic-video-only"]

    worker_registry.register_worker({
        "name": "dynamic-image-b",
        "url": "https://dynamic-b.example",
        "daily_jobs": 3,
        "capabilities": ["faceswap-image"],
    }, "registry-secret")

    attempted = []
    class Response:
        def __init__(self, status_code=200, content=b"", payload=None):
            self.status_code = status_code
            self.is_success = 200 <= status_code < 300
            self.content = content
            self._payload = payload or {}
        def json(self):
            return self._payload

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *_args): return False
        async def get(self, url, **_kwargs):
            return Response(payload={"status": "online"})
        async def post(self, url, **_kwargs):
            attempted.append(url)
            if "dynamic-a.example" in url:
                return Response(status_code=503)
            return Response(content=b"dynamic-worker-result")

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **_kwargs: Client())
    worker_pool._cursor = 0
    result, name = asyncio.run(worker_pool.dispatch_faceswap(b"source", b"target"))

    assert result == b"dynamic-worker-result"
    assert name == "dynamic-image-b"
    assert attempted == [
        "https://dynamic-a.example/api/faceswap",
        "https://dynamic-b.example/api/faceswap",
    ]
    assert worker_pool._used_today("dynamic-image-a") == 0  # failed image job is refunded
    assert worker_pool._used_today("dynamic-image-b") == 1
    assert worker_pool._used_today("dynamic-video-only") == 0



def test_failed_enhancement_worker_quota_is_refunded(monkeypatch, tmp_path):
    import asyncio
    import pytest

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "enhance-refund.sqlite3"))
    monkeypatch.setenv("WORKERS_JSON", json.dumps([
        {"name": "enhance-a", "url": "https://enhance-a.example", "daily_jobs": 2}
    ]))

    class Response:
        status_code = 503
        is_success = False
        content = b""
        headers = {}
        def json(self): return {"status": "online"}

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs): return Response()
        async def post(self, url, **kwargs): return Response()

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    with pytest.raises(RuntimeError, match="No worker could enhance"):
        asyncio.run(worker_pool.dispatch_enhance(b"image"))
    assert worker_pool._used_today("enhance-a") == 0


def test_failed_video_faceswap_worker_quota_is_refunded(monkeypatch, tmp_path):
    import asyncio
    import pytest

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "video-refund.sqlite3"))
    monkeypatch.setenv("WORKERS_JSON", json.dumps([
        {"name": "video-a", "url": "https://video-a.example", "daily_jobs": 2}
    ]))

    class Response:
        status_code = 503
        is_success = False
        content = b""
        def json(self): return {"status": "online"}

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, **kwargs): return Response()
        async def post(self, url, **kwargs): return Response()

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", lambda **kwargs: Client())
    with pytest.raises(RuntimeError, match="No worker could process this video"):
        asyncio.run(worker_pool.dispatch_video_faceswap(b"face", b"video"))
    assert worker_pool._used_today("video-a") == 0

def test_status_probe_concurrency_is_bounded_and_tolerates_invalid_config(monkeypatch):
    monkeypatch.setenv("POOL_STATUS_CONCURRENCY", "not-a-number")
    assert worker_pool._status_probe_concurrency() == 10

    monkeypatch.setenv("POOL_STATUS_CONCURRENCY", "0")
    assert worker_pool._status_probe_concurrency() == 1

    monkeypatch.setenv("POOL_STATUS_CONCURRENCY", "99")
    assert worker_pool._status_probe_concurrency() == 10

    monkeypatch.setenv("POOL_STATUS_CONCURRENCY", "4")
    assert worker_pool._status_probe_concurrency() == 4



def test_video_face_detection_fails_clearly_when_no_worker_is_configured(monkeypatch):
    import asyncio
    import pytest

    monkeypatch.delenv("WORKERS_JSON", raising=False)
    monkeypatch.setattr(worker_pool, "_workers", lambda _capability: [])
    with pytest.raises(RuntimeError, match="No remote workers are configured"):
        asyncio.run(worker_pool.dispatch_video_face_detection(b"video-bytes"))


def test_video_face_detection_fails_clearly_when_no_worker_is_in_active_window(monkeypatch):
    import asyncio
    import pytest

    worker = {
        "name": "sleeping-video-worker",
        "url": "https://sleeping-worker.example",
        "api_key": "",
        "daily_jobs": 2,
        "capabilities": ["video-detect"],
    }
    monkeypatch.setattr(worker_pool, "_workers", lambda _capability: [worker])
    monkeypatch.setattr(
        worker_pool,
        "scheduled_workers",
        lambda _workers: ([], [], [worker], []),
    )

    class UnexpectedClient:
        def __init__(self, **_kwargs):
            raise AssertionError("HTTP client must not be created when no worker is active")

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", UnexpectedClient)
    with pytest.raises(RuntimeError, match="No workers are inside an active rotation window"):
        asyncio.run(worker_pool.dispatch_video_face_detection(b"video-bytes"))


def test_video_face_detection_enforces_daily_quota_before_dispatch(monkeypatch, tmp_path):
    import asyncio
    import pytest

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "video-detect-quota.sqlite3"))
    worker = {
        "name": "quota-video-worker",
        "url": "https://quota-video.example",
        "api_key": "",
        "daily_jobs": 1,
        "capabilities": ["video-detect"],
    }
    monkeypatch.setattr(worker_pool, "_workers", lambda _capability: [worker])
    monkeypatch.setattr(worker_pool, "scheduled_workers", lambda _workers: ([worker], [], [], []))
    assert worker_pool._try_reserve_job(worker["name"], worker["daily_jobs"])

    posts = []
    class Response:
        status_code = 200
        is_success = True
        def json(self): return {"status": "online"}

    class Client:
        def __init__(self, **_kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *_args): return False
        async def get(self, *_args, **_kwargs): return Response()
        async def post(self, *args, **kwargs):
            posts.append(args[0])
            return Response()

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", Client)
    with pytest.raises(RuntimeError, match="daily quota reached"):
        asyncio.run(worker_pool.dispatch_video_face_detection(b"video"))
    assert posts == []
    assert worker_pool._used_today(worker["name"]) == 1


def test_video_face_detection_refunds_failed_worker_and_fails_over(monkeypatch, tmp_path):
    import asyncio

    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "video-detect-failover.sqlite3"))
    workers = [
        {"name": "detect-a", "url": "https://detect-a.example", "api_key": "", "daily_jobs": 2, "capabilities": ["video-detect"]},
        {"name": "detect-b", "url": "https://detect-b.example", "api_key": "", "daily_jobs": 2, "capabilities": ["video-detect"]},
    ]
    monkeypatch.setattr(worker_pool, "_workers", lambda _capability: workers)
    monkeypatch.setattr(worker_pool, "scheduled_workers", lambda _workers: (workers, [], [], []))
    worker_pool._cursor = 0
    attempted = []

    class Response:
        def __init__(self, status_code=200, payload=None):
            self.status_code = status_code
            self.is_success = 200 <= status_code < 300
            self._payload = payload or {}
        def json(self): return self._payload

    class Client:
        def __init__(self, **_kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *_args): return False
        async def get(self, *_args, **_kwargs): return Response(payload={"status": "online"})
        async def post(self, url, **_kwargs):
            attempted.append(url)
            if "detect-a" in url:
                return Response(503)
            return Response(payload={"faces": [{"face_id": 1}]})

    monkeypatch.setattr(worker_pool.httpx, "AsyncClient", Client)
    result, name = asyncio.run(worker_pool.dispatch_video_face_detection(b"video"))
    assert name == "detect-b"
    assert result == {"faces": [{"face_id": 1}]}
    assert attempted == [
        "https://detect-a.example/api/video-faces",
        "https://detect-b.example/api/video-faces",
    ]
    assert worker_pool._used_today("detect-a") == 0
    assert worker_pool._used_today("detect-b") == 1
