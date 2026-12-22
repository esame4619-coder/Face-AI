"""Central scheduler for a configurable pool of independently hosted workers.

Workers are opt-in and explicitly configured with WORKERS_JSON. The scheduler
never creates accounts, bypasses provider limits, or assumes free capacity.
"""
import asyncio
from contextlib import contextmanager
import json
import os
import re
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse, urljoin

import httpx
from rotation_policy import scheduled_workers, next_rotation_transition

_MAX_FAILOVER = 64  # Try the full practical pool before declaring a capability unavailable.
_REQUEST_TIMEOUT = 900.0
_selection_lock = asyncio.Lock()
_dispatch_slots = asyncio.Semaphore(4)
_cursor = 0


def _workers(capability: str | None = None) -> list[dict[str, Any]]:
    raw = os.getenv("WORKERS_JSON", "").strip()
    if not raw:
        items = []
    else:
        try:
            items = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError("WORKERS_JSON must contain a valid JSON array") from exc
    if not isinstance(items, list):
        raise RuntimeError("WORKERS_JSON must be a JSON array")
    result = []
    for item in items:
        if not isinstance(item, dict) or not item.get("url") or not item.get("name"):
            continue
        url = str(item["url"]).strip().rstrip("/")
        parsed = urlparse(url)
        secure_url = parsed.scheme == "https" and bool(parsed.hostname)
        loopback_url = parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost"}
        internal_http = (
            os.getenv("ALLOW_INSECURE_WORKER_URLS", "").lower() == "true"
            and parsed.scheme == "http"
            and bool(parsed.hostname)
            and re.fullmatch(r"[a-zA-Z0-9-]+", parsed.hostname) is not None
        )
        if not (secure_url or loopback_url or internal_http):
            continue
        try:
            daily_jobs = max(0, int(item.get("daily_jobs", 0)))
        except (TypeError, ValueError, OverflowError):
            # A malformed entry must not take the entire pool offline.
            continue
        raw_capabilities = item.get("capabilities")
        # Backward compatibility: older WORKERS_JSON entries were FaceFusion workers.
        # Do not accidentally advertise them as voice/music workers.
        capabilities = (
            [str(value).strip().lower() for value in raw_capabilities]
            if isinstance(raw_capabilities, list)
            else ["faceswap-image", "faceswap-video", "video-detect", "enhance"]
        )
        if capability is not None and capability not in capabilities:
            continue
        result.append({
            "name": str(item["name"]),
            "url": url,
            "api_key": str(item.get("api_key", "")),
            "daily_jobs": daily_jobs,
            "rotation": item.get("rotation", {}) if isinstance(item.get("rotation", {}), dict) else {},
            "capabilities": capabilities,
        })
    # Dynamically registered workers are merged with the explicit static list.
    # A heartbeat older than WORKER_HEARTBEAT_TTL_SECONDS is treated as stale.
    try:
        from worker_registry import registered_workers
    except ImportError:
        # Static-only deployments may intentionally omit the registry module.
        registered_workers = None
    if registered_workers is not None:
        # Do not silently hide a broken registry/database. A false empty pool
        # can route work to an unintended local fallback and conceal lost workers.
        known = {item["name"] for item in result}
        for item in registered_workers(capability):
            if item["name"] not in known:
                result.append(item)
    return result


def has_workers(capability: str | None = None) -> bool:
    """Return whether at least one configured or live worker can serve a capability."""
    return bool(_workers(capability))


def _status_probe_concurrency() -> int:
    """Bound health probes and tolerate malformed deployment configuration."""
    try:
        configured = int(os.getenv("POOL_STATUS_CONCURRENCY", "10"))
    except (TypeError, ValueError, OverflowError):
        configured = 10
    return min(10, max(1, configured))


def _db_path() -> str:
    path = Path(os.getenv("POOL_DB_PATH", "/tmp/general-ai-worker-pool.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)

@contextmanager
def _usage_connection(timeout: float = 30, isolation_level: str | None = ""):
    """Always close SQLite handles; the connection context manager only commits."""
    db = sqlite3.connect(_db_path(), timeout=timeout, isolation_level=isolation_level)
    try:
        db.execute(f"PRAGMA busy_timeout={max(1, int(timeout * 1000))}")
        yield db
    finally:
        db.close()


def _used_today(name: str) -> int:
    today = datetime.now(timezone.utc).date().isoformat()
    with _usage_connection(timeout=10) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS worker_usage (
            worker TEXT NOT NULL, day TEXT NOT NULL, jobs INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(worker, day)
        )""")
        row = db.execute(
            "SELECT jobs FROM worker_usage WHERE worker=? AND day=?",
            (name, today),
        ).fetchone()
        return int(row[0]) if row else 0


def _try_reserve_job(name: str, daily_limit: int) -> bool:
    today = datetime.now(timezone.utc).date().isoformat()
    with _usage_connection(timeout=30, isolation_level=None) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS worker_usage (
            worker TEXT NOT NULL, day TEXT NOT NULL, jobs INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(worker, day)
        )""")
        # Acquire the write lock before reading the current count. Starting the
        # transaction only at the later INSERT allows concurrent callers to read
        # the same stale count and over-reserve the daily quota.
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT jobs FROM worker_usage WHERE worker=? AND day=?",
            (name, today),
        ).fetchone()
        used = int(row[0]) if row else 0
        if daily_limit and used >= daily_limit:
            db.execute("COMMIT")
            return False
        db.execute(
            """INSERT INTO worker_usage(worker, day, jobs) VALUES(?, ?, 1)
            ON CONFLICT(worker, day) DO UPDATE SET jobs=jobs+1""",
            (name, today),
        )
        db.execute("COMMIT")
        return True


def _release_reserved_job(name: str, day: str) -> None:
    """Refund one reservation when a voice worker did not complete a valid job."""
    with _usage_connection(timeout=30, isolation_level=None) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS worker_usage (
            worker TEXT NOT NULL, day TEXT NOT NULL, jobs INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(worker, day)
        )""")
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "UPDATE worker_usage SET jobs=MAX(0, jobs-1) WHERE worker=? AND day=?",
            (name, day),
        )
        db.execute("COMMIT")


async def pool_status() -> dict[str, Any]:
    workers = _workers()
    status = []
    now = datetime.now(timezone.utc)
    active, warming, sleeping, invalid = scheduled_workers(workers, now)
    states = {w["name"]: "active" for w in active}
    states.update({w["name"]: "warming" for w in warming})
    states.update({w["name"]: "sleeping" for w in sleeping})
    states.update({name: "invalid" for name in invalid})
    probe_limit = asyncio.Semaphore(_status_probe_concurrency())

    async def inspect_worker(client: httpx.AsyncClient, worker: dict[str, Any]) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {worker['api_key']}"} if worker["api_key"] else {}
        async with probe_limit:
            try:
                response = await client.get(
                    worker["url"] + "/health", headers=headers, timeout=8.0
                )
                online = response.is_success and response.json().get("status") == "online"
            except Exception:
                online = False
        used = await asyncio.to_thread(_used_today, worker["name"])
        limit = worker["daily_jobs"]
        quota_ok = not limit or used < limit
        state = states.get(worker["name"], "invalid")
        accepting = state == "active" and online and quota_ok
        return {
            "name": worker["name"],
            "online": online,
            "health_state": "healthy" if online else "unreachable",
            "jobs_used_today": used,
            "daily_jobs_limit": limit if limit else None,
            "available_by_quota": quota_ok,
            "rotation_state": state,
            "accepting_new_jobs": accepting,
        }

    async with httpx.AsyncClient(timeout=8.0) as client:
        status = await asyncio.gather(
            *(inspect_worker(client, worker) for worker in workers)
        )
    healthy_active = sum(
        1 for item in status
        if item["rotation_state"] == "active" and item["online"]
    )
    ready_active = sum(1 for item in status if item["accepting_new_jobs"])
    try:
        minimum_active = max(1, int(os.getenv("MIN_ACTIVE_WORKERS", "1")))
    except ValueError:
        minimum_active = 1
    coverage_gap = len(active) < minimum_active or ready_active < minimum_active
    return {
        "configured": len(workers),
        "active_scheduled": len(active),
        "healthy_active": healthy_active,
        "ready_active": ready_active,
        "minimum_active_required": minimum_active,
        "warming": len(warming),
        "sleeping": len(sleeping),
        "invalid_rotation": len(invalid),
        "coverage_gap": coverage_gap,
        "next_transition": next_rotation_transition(workers, now),
        "workers": status,
    }


async def dispatch_faceswap(source: bytes, target: bytes) -> tuple[bytes, str]:
    global _cursor
    workers = _workers("faceswap-image")
    if not workers:
        raise RuntimeError("No remote workers are configured")
    active, warming, sleeping, invalid = scheduled_workers(workers)
    async with _dispatch_slots:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT) as client:
            # Probe upcoming workers during warm-up; they receive no jobs until active.
            for candidate in warming:
                candidate_headers = {"Authorization": f"Bearer {candidate['api_key']}"} if candidate["api_key"] else {}
                try:
                    await client.get(candidate["url"] + "/health", headers=candidate_headers, timeout=8.0)
                except Exception:
                    pass
            if not active:
                raise RuntimeError("No workers are inside an active rotation window")
            async with _selection_lock:
                start = _cursor % len(active)
                _cursor = (_cursor + 1) % len(active)
            ordered = active[start:] + active[:start]
            attempted = 0
            errors = []
            for worker in ordered:
                if attempted >= min(_MAX_FAILOVER, len(ordered)):
                    break
                attempted += 1
                headers = {"Authorization": f"Bearer {worker['api_key']}"} if worker["api_key"] else {}
                try:
                    health = await client.get(worker["url"] + "/health", headers=headers, timeout=8.0)
                    if not health.is_success or health.json().get("status") != "online":
                        errors.append(f"{worker['name']}: unhealthy")
                        continue
                    reserved = await asyncio.to_thread(
                        _try_reserve_job, worker["name"], worker["daily_jobs"]
                    )
                    if not reserved:
                        errors.append(f"{worker['name']}: daily quota reached")
                        continue
                    reservation_day = datetime.now(timezone.utc).date().isoformat()
                    completed = False
                    try:
                        response = await client.post(
                            worker["url"] + "/api/faceswap",
                            files={
                                "source": ("source.png", source, "image/png"),
                                "target": ("target.png", target, "image/png"),
                            },
                            headers=headers,
                        )
                        if response.is_success and response.content:
                            completed = True
                            return response.content, worker["name"]
                        errors.append(f"{worker['name']}: HTTP {response.status_code}")
                    finally:
                        if not completed:
                            await asyncio.to_thread(_release_reserved_job, worker["name"], reservation_day)
                except Exception as exc:
                    errors.append(f"{worker['name']}: {type(exc).__name__}")
            detail = "; ".join(errors[-3:]) or "All configured workers reached their daily quota"
            raise RuntimeError("No worker could process this request. " + detail)


async def dispatch_enhance(image: bytes) -> tuple[bytes, str, str]:
    """Dispatch one enhancement job to a healthy worker with its EDSR/Pillow engine."""
    global _cursor
    workers = _workers("enhance")
    if not workers:
        raise RuntimeError("No remote workers are configured")
    active, warming, sleeping, invalid = scheduled_workers(workers)
    async with _dispatch_slots:
        async with httpx.AsyncClient(timeout=900.0) as client:
            if not active:
                raise RuntimeError("No workers are inside an active rotation window")
            async with _selection_lock:
                start = _cursor % len(active)
                _cursor = (_cursor + 1) % len(active)
            ordered = active[start:] + active[:start]
            errors = []
            for worker in ordered[:_MAX_FAILOVER]:
                headers = {"Authorization": f"Bearer {worker['api_key']}"} if worker["api_key"] else {}
                try:
                    health = await client.get(worker["url"] + "/health", headers=headers, timeout=8.0)
                    if not health.is_success or health.json().get("status") != "online":
                        errors.append(f"{worker['name']}: unhealthy")
                        continue
                    reserved = await asyncio.to_thread(_try_reserve_job, worker["name"], worker["daily_jobs"])
                    if not reserved:
                        errors.append(f"{worker['name']}: daily quota reached")
                        continue
                    reservation_day = datetime.now(timezone.utc).date().isoformat()
                    completed = False
                    try:
                        response = await client.post(
                            worker["url"] + "/api/enhance",
                            files={"image": ("image.png", image, "image/png")},
                            headers=headers,
                        )
                        if response.is_success and response.content:
                            engine = response.headers.get("X-Enhancement-Engine", "unknown")
                            completed = True
                            return response.content, worker["name"], engine
                        errors.append(f"{worker['name']}: HTTP {response.status_code}")
                    finally:
                        if not completed:
                            await asyncio.to_thread(_release_reserved_job, worker["name"], reservation_day)
                except Exception as exc:
                    errors.append(f"{worker['name']}: {type(exc).__name__}")
            raise RuntimeError("No worker could enhance this image. " + "; ".join(errors[-3:]))


async def dispatch_video_faceswap(source: bytes, target_video: bytes, reference_frame_number: int = 0, reference_face_position: int = 0) -> tuple[bytes, str]:
    """Dispatch one video face-swap job through the same quota and rotation pool."""
    global _cursor
    workers = _workers("faceswap-video")
    if not workers:
        raise RuntimeError("No remote workers are configured")
    active, warming, sleeping, invalid = scheduled_workers(workers)
    async with _dispatch_slots:
        async with httpx.AsyncClient(timeout=3600.0) as client:
            for candidate in warming:
                headers = {"Authorization": f"Bearer {candidate['api_key']}"} if candidate["api_key"] else {}
                try:
                    await client.get(candidate["url"] + "/health", headers=headers, timeout=8.0)
                except Exception:
                    pass
            if not active:
                raise RuntimeError("No workers are inside an active rotation window")
            async with _selection_lock:
                start = _cursor % len(active)
                _cursor = (_cursor + 1) % len(active)
            ordered = active[start:] + active[:start]
            errors = []
            for worker in ordered[:_MAX_FAILOVER]:
                headers = {"Authorization": f"Bearer {worker['api_key']}"} if worker["api_key"] else {}
                try:
                    health = await client.get(worker["url"] + "/health", headers=headers, timeout=8.0)
                    if not health.is_success or health.json().get("status") != "online":
                        errors.append(f"{worker['name']}: unhealthy")
                        continue
                    reserved = await asyncio.to_thread(_try_reserve_job, worker["name"], worker["daily_jobs"])
                    if not reserved:
                        errors.append(f"{worker['name']}: daily quota reached")
                        continue
                    reservation_day = datetime.now(timezone.utc).date().isoformat()
                    completed = False
                    try:
                        response = await client.post(
                            worker["url"] + "/api/faceswap-video",
                            files={
                                "source": ("source.png", source, "image/png"),
                                "target_video": ("target.mp4", target_video, "video/mp4"),
                            },
                            data={
                                "reference_frame_number": str(max(0, reference_frame_number)),
                                "reference_face_position": str(max(0, reference_face_position)),
                            },
                            headers=headers,
                        )
                        if response.is_success and response.content:
                            completed = True
                            return response.content, worker["name"]
                        errors.append(f"{worker['name']}: HTTP {response.status_code}")
                    finally:
                        if not completed:
                            await asyncio.to_thread(_release_reserved_job, worker["name"], reservation_day)
                except Exception as exc:
                    errors.append(f"{worker['name']}: {type(exc).__name__}")
            raise RuntimeError("No worker could process this video. " + "; ".join(errors[-3:]))

 
async def dispatch_video_face_detection(target_video: bytes) -> tuple[dict[str, Any], str]:
    """Ask an active worker to detect selectable faces in a video."""
    global _cursor
    workers = _workers("video-detect")
    if not workers:
        raise RuntimeError("No remote workers are configured")
    active, warming, sleeping, invalid = scheduled_workers(workers)
    async with _dispatch_slots:
        async with httpx.AsyncClient(timeout=900.0) as client:
            if not active:
                raise RuntimeError("No workers are inside an active rotation window")
            async with _selection_lock:
                start = _cursor % len(active)
                _cursor = (_cursor + 1) % len(active)
            ordered = active[start:] + active[:start]
            errors = []
            for worker in ordered[:_MAX_FAILOVER]:
                headers = {"Authorization": f"Bearer {worker['api_key']}"} if worker["api_key"] else {}
                try:
                    health = await client.get(worker["url"] + "/health", headers=headers, timeout=8.0)
                    if not health.is_success or health.json().get("status") != "online":
                        errors.append(f"{worker['name']}: unhealthy")
                        continue
                    reservation_day = datetime.now(timezone.utc).date().isoformat()
                    if not await asyncio.to_thread(_try_reserve_job, worker["name"], worker["daily_jobs"]):
                        errors.append(f"{worker['name']}: daily quota reached")
                        continue
                    completed = False
                    try:
                        response = await client.post(
                            worker["url"] + "/api/video-faces",
                            files={"target_video": ("target.mp4", target_video, "video/mp4")},
                            headers=headers,
                        )
                        if response.is_success:
                            completed = True
                            return response.json(), worker["name"]
                        errors.append(f"{worker['name']}: HTTP {response.status_code}")
                    finally:
                        if not completed:
                            await asyncio.to_thread(_release_reserved_job, worker["name"], reservation_day)
                except Exception as exc:
                    errors.append(f"{worker['name']}: {type(exc).__name__}")
            raise RuntimeError("No worker could detect faces. " + "; ".join(errors[-3:]))


async def dispatch_chatterbox(reference_audio: bytes, filename: str, content_type: str, data: dict[str, str]) -> tuple[bytes, str, str]:
    """Run Chatterbox through live voice-capable workers with quotas and failover."""
    global _cursor
    workers = _workers("voice")
    if not workers:
        raise RuntimeError("No dynamic voice workers are configured")
    active, _, _, _ = scheduled_workers(workers)
    if not active:
        raise RuntimeError("No voice workers are inside an active rotation window")
    errors = []
    async with _selection_lock:
        start = _cursor % len(active)
        _cursor = (start + 1) % len(active)
    ordered = active[start:] + active[:start]
    async with _dispatch_slots:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT) as client:
            for worker in ordered[:_MAX_FAILOVER]:
                headers = {"Authorization": f"Bearer {worker['api_key']}"} if worker["api_key"] else {}
                try:
                    health = await client.get(worker["url"] + "/health", headers=headers, timeout=8.0)
                    if not health.is_success or health.json().get("status") != "online":
                        errors.append(f"{worker['name']}: unhealthy")
                        continue
                    reservation_day = datetime.now(timezone.utc).date().isoformat()
                    if not await asyncio.to_thread(_try_reserve_job, worker["name"], worker["daily_jobs"]):
                        errors.append(f"{worker['name']}: daily quota reached")
                        continue
                    completed = False
                    try:
                        response = await client.post(
                            worker["url"] + "/generate",
                            data=data,
                            files={"reference_audio": (filename, reference_audio, content_type)},
                            headers=headers,
                        )
                        media_type = response.headers.get("content-type", "application/octet-stream").split(";")[0]
                        if response.is_success and response.content and media_type.startswith("audio/"):
                            completed = True
                            return response.content, worker["name"], media_type
                        errors.append(f"{worker['name']}: HTTP {response.status_code} or invalid audio")
                    finally:
                        if not completed:
                            await asyncio.to_thread(_release_reserved_job, worker["name"], reservation_day)
                except Exception as exc:
                    errors.append(f"{worker['name']}: {type(exc).__name__}")
    raise RuntimeError("No voice worker could process this request. " + "; ".join(errors[-3:]))


async def dispatch_ace_step(payload: dict[str, Any]) -> tuple[bytes, str]:
    """Submit, poll and download one ACE-Step task on a single music worker; fail over safely."""
    global _cursor
    workers = _workers("songs")
    if not workers:
        raise RuntimeError("No dynamic music workers are configured")
    active, _, _, _ = scheduled_workers(workers)
    if not active:
        raise RuntimeError("No music workers are inside an active rotation window")
    errors = []
    async with _selection_lock:
        start = _cursor % len(active)
        _cursor = (start + 1) % len(active)
    ordered = active[start:] + active[:start]
    async with _dispatch_slots:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT) as client:
            for worker in ordered[:_MAX_FAILOVER]:
                base = worker["url"].rstrip("/")
                headers = {"Authorization": f"Bearer {worker['api_key']}"} if worker["api_key"] else {}
                try:
                    health = await client.get(base + "/health", headers=headers, timeout=8.0)
                    if not health.is_success or health.json().get("status") != "online":
                        errors.append(f"{worker['name']}: unhealthy")
                        continue
                    if not await asyncio.to_thread(_try_reserve_job, worker["name"], worker["daily_jobs"]):
                        errors.append(f"{worker['name']}: daily quota reached")
                        continue
                    reservation_day = datetime.now(timezone.utc).date().isoformat()
                    completed = False
                    try:
                        submitted = await client.post(base + "/release_task", json=payload, headers=headers)
                        submitted.raise_for_status()
                        task_id = (submitted.json().get("data") or {}).get("task_id")
                        if not task_id:
                            raise RuntimeError("ACE-Step did not return task_id")
                        deadline = asyncio.get_running_loop().time() + _REQUEST_TIMEOUT - 15
                        task_result = None
                        while asyncio.get_running_loop().time() < deadline:
                            await asyncio.sleep(5)
                            queried = await client.post(
                                base + "/query_result",
                                json={"task_id_list": [task_id]},
                                headers=headers,
                            )
                            queried.raise_for_status()
                            entries = queried.json().get("data") or []
                            if not entries:
                                continue
                            entry = entries[0]
                            if entry.get("status") == 2:
                                raise RuntimeError("ACE-Step task failed")
                            if entry.get("status") == 1:
                                raw = entry.get("result", "[]")
                                try:
                                    parsed = json.loads(raw) if isinstance(raw, str) else raw
                                except json.JSONDecodeError:
                                    parsed = []
                                task_result = parsed[0] if isinstance(parsed, list) and parsed else parsed if isinstance(parsed, dict) else None
                                break
                        if not task_result or not task_result.get("file"):
                            raise TimeoutError("ACE-Step task timed out or returned no file")
                        audio_url = urljoin(base + "/", str(task_result["file"]))
                        # Never allow a worker to redirect the manager to an unrelated host.
                        from urllib.parse import urlparse
                        parsed_audio = urlparse(audio_url)
                        parsed_base = urlparse(base)
                        if (
                            parsed_audio.scheme != parsed_base.scheme
                            or parsed_audio.hostname != parsed_base.hostname
                            or parsed_audio.port != parsed_base.port
                            or parsed_audio.username
                            or parsed_audio.password
                        ):
                            raise RuntimeError("ACE-Step returned an unsafe audio URL")
                        audio = await client.get(audio_url, headers=headers)
                        audio.raise_for_status()
                        media_type = audio.headers.get("content-type", "audio/mpeg").split(";")[0]
                        if not audio.content or len(audio.content) > _MAX_AUDIO_RESULT_BYTES or not (media_type.startswith("audio/") or media_type == "application/octet-stream"):
                            raise RuntimeError("ACE-Step returned invalid audio")
                        completed = True
                        return audio.content, worker["name"]
                    finally:
                        if not completed:
                            await asyncio.to_thread(_release_reserved_job, worker["name"], reservation_day)
                except Exception as exc:
                    errors.append(f"{worker['name']}: {type(exc).__name__}")
    raise RuntimeError("No music worker could process this request. " + "; ".join(errors[-3:]))


_MAX_AUDIO_RESULT_BYTES = 100 * 1024 * 1024
