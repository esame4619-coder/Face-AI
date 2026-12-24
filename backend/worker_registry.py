"""Authenticated dynamic worker registration and heartbeat registry."""
import ipaddress
import json
import os
import re
import secrets
from contextlib import contextmanager
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlparse


_ALLOWED_CAPABILITIES = {
    "faceswap-image", "faceswap-video", "video-detect", "enhance",
    "voice", "songs", "shorts", "voice-effects",
}


def _db_path():
    path = Path(os.getenv("POOL_DB_PATH", "/tmp/general-ai-worker-pool.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)


@contextmanager
def _connect():
    """Yield a configured SQLite connection and always release its file handle."""
    db = sqlite3.connect(_db_path(), timeout=30)
    try:
        db.execute("PRAGMA busy_timeout=30000")
        db.execute("""CREATE TABLE IF NOT EXISTS worker_registry (
          name TEXT PRIMARY KEY,url TEXT NOT NULL,api_key TEXT NOT NULL DEFAULT '',
          capabilities TEXT NOT NULL,daily_jobs INTEGER NOT NULL DEFAULT 0,
          last_seen TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 1)""")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _authorized(token):
    expected = os.getenv("WORKER_REGISTRATION_TOKEN", "").strip()
    return bool(expected and token and secrets.compare_digest(token, expected))


def _heartbeat_ttl_seconds():
    """Keep a malformed deployment setting from taking worker discovery offline."""
    try:
        configured = int(os.getenv("WORKER_HEARTBEAT_TTL_SECONDS", "180"))
    except (TypeError, ValueError, OverflowError):
        configured = 180
    return min(86400, max(30, configured))


def _validate(payload):
    if not isinstance(payload, dict):
        raise ValueError("Worker registration payload must be an object")

    name = str(payload.get("name", "")).strip()
    url = str(payload.get("url", "")).strip().rstrip("/")
    parsed = urlparse(url)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{1,63}", name):
        raise ValueError("Invalid worker name")
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Worker URL must be a clean HTTPS URL")

    hostname = parsed.hostname.rstrip(".").lower()
    if hostname == "localhost" or hostname.endswith((".localhost", ".local")):
        raise ValueError("Worker URL must not target a local host")
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        address = None
    if address is not None and not address.is_global:
        raise ValueError("Worker URL must not target a private or reserved IP address")

    raw_capabilities = payload.get("capabilities", [])
    if (
        not isinstance(raw_capabilities, list)
        or not raw_capabilities
        or len(raw_capabilities) > len(_ALLOWED_CAPABILITIES)
    ):
        raise ValueError("Capabilities must be a non-empty list")
    if any(not isinstance(value, str) for value in raw_capabilities):
        raise ValueError("Capabilities must be strings")
    normalized_capabilities = [value.strip().lower() for value in raw_capabilities]
    if len(set(normalized_capabilities)) != len(normalized_capabilities):
        raise ValueError("Capabilities must not contain duplicates")
    capabilities = sorted(normalized_capabilities)
    if not capabilities or any(value not in _ALLOWED_CAPABILITIES for value in capabilities):
        raise ValueError("Unsupported capability")

    try:
        daily_jobs = int(payload.get("daily_jobs", 0))
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Daily job limit must be an integer") from None
    if daily_jobs < 1 or daily_jobs > 10000:
        raise ValueError("Daily job limit must be between 1 and 10000")

    api_key = payload.get("api_key", "")
    if not isinstance(api_key, str) or len(api_key) > 512:
        raise ValueError("Worker API key is invalid")
    if any(ord(char) < 32 or ord(char) == 127 for char in api_key):
        raise ValueError("Worker API key contains invalid characters")

    return {
        "name": name,
        "url": url,
        "api_key": api_key.strip(),
        "capabilities": capabilities,
        "daily_jobs": daily_jobs,
    }


def register_worker(payload, token):
    if not _authorized(token):
        raise PermissionError("Worker registration is not authorized")
    item = _validate(payload)
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as db:
        try:
            maximum = min(256, max(1, int(os.getenv("MAX_REGISTERED_WORKERS", "64"))))
        except (TypeError, ValueError, OverflowError):
            maximum = 64
        existing = db.execute("SELECT 1 FROM worker_registry WHERE name=?", (item["name"],)).fetchone()
        count = db.execute("SELECT COUNT(*) FROM worker_registry WHERE enabled=1").fetchone()[0]
        if existing is None and count >= maximum:
            raise ValueError("Maximum registered worker capacity reached")
        db.execute("""INSERT INTO worker_registry(name,url,api_key,capabilities,daily_jobs,last_seen,enabled)
        VALUES(?,?,?,?,?,?,1) ON CONFLICT(name) DO UPDATE SET url=excluded.url,api_key=excluded.api_key,
        capabilities=excluded.capabilities,daily_jobs=excluded.daily_jobs,last_seen=excluded.last_seen,enabled=1""",
        (item["name"], item["url"], item["api_key"], json.dumps(item["capabilities"]), item["daily_jobs"], now))
    return {
        "name": item["name"],
        "registered": True,
        "last_seen": now,
        "capabilities": item["capabilities"],
    }


def heartbeat_worker(name, token):
    if not _authorized(token):
        raise PermissionError("Worker heartbeat is not authorized")
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as db:
        cur = db.execute(
            "UPDATE worker_registry SET last_seen=? WHERE name=? AND enabled=1",
            (now, name),
        )
        if cur.rowcount != 1:
            raise KeyError("Worker is not registered")
    return {"name": name, "heartbeat": "accepted", "last_seen": now}


def registered_workers(capability=None):
    ttl = _heartbeat_ttl_seconds()
    cutoff = (datetime.now(timezone.utc) - timedelta(seconds=ttl)).isoformat()
    with _connect() as db:
        rows = db.execute(
            "SELECT name,url,api_key,daily_jobs,capabilities FROM worker_registry "
            "WHERE enabled=1 AND last_seen>=? ORDER BY name",
            (cutoff,),
        ).fetchall()
    result = []
    for row in rows:
        capabilities = json.loads(row[4])
        if capability is None or capability in capabilities:
            result.append({
                "name": row[0],
                "url": row[1],
                "api_key": row[2],
                "daily_jobs": row[3],
                "rotation": {},
                "capabilities": capabilities,
            })
    return result


def registry_status():
    ttl = _heartbeat_ttl_seconds()
    cutoff = (datetime.now(timezone.utc) - timedelta(seconds=ttl)).isoformat()
    with _connect() as db:
        rows = db.execute(
            "SELECT name,url,capabilities,daily_jobs,last_seen,"
            "CASE WHEN last_seen>=? THEN 1 ELSE 0 END "
            "FROM worker_registry WHERE enabled=1 ORDER BY name",
            (cutoff,),
        ).fetchall()
    return {
        "registered": len(rows),
        "online": sum(row[5] for row in rows),
        "heartbeat_ttl_seconds": ttl,
        "workers": [
            {
                "name": row[0],
                "url": row[1],
                "capabilities": json.loads(row[2]),
                "daily_jobs": row[3],
                "last_seen": row[4],
                "online": bool(row[5]),
            }
            for row in rows
        ],
    }

def authenticate_worker(name, api_key):
    """Authenticate a registered worker and return its registered capabilities."""
    if not isinstance(api_key, str) or not api_key:
        raise PermissionError("Worker credentials are required")
    with _connect() as db:
        row = db.execute(
            "SELECT api_key,capabilities,enabled FROM worker_registry WHERE name=?",
            (name,),
        ).fetchone()
    if not row or not row[2] or not row[0] or not secrets.compare_digest(row[0], api_key):
        raise PermissionError("Worker credentials are invalid")
    return json.loads(row[1])
