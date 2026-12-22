"""Durable SQLite job lifecycle primitives for the General AI worker pool.

This module is deliberately storage/transport agnostic. The control-plane API
can call these operations while worker execution remains in worker_pool.py.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

_STATES = {"queued", "leased", "running", "succeeded", "failed", "cancelled"}
_TERMINAL = {"succeeded", "failed", "cancelled"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(value: datetime | None = None) -> str:
    return (value or _now()).isoformat(timespec="microseconds")


def _db_path() -> str:
    path = Path(os.getenv("POOL_DB_PATH", "/tmp/general-ai-worker-pool.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)


@contextmanager
def _db():
    conn = sqlite3.connect(_db_path(), timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("""CREATE TABLE IF NOT EXISTS jobs (
            job_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            idempotency_key TEXT NOT NULL,
            request_hash TEXT NOT NULL,
            capability TEXT NOT NULL,
            payload TEXT NOT NULL,
            state TEXT NOT NULL,
            attempt INTEGER NOT NULL DEFAULT 0,
            max_attempts INTEGER NOT NULL DEFAULT 3,
            worker_id TEXT,
            lease_token_hash TEXT,
            lease_expires_at TEXT,
            output_ref TEXT,
            error_code TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(user_id, idempotency_key)
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS jobs_queue_idx ON jobs(state, capability, created_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS jobs_lease_idx ON jobs(state, lease_expires_at)")
        yield conn
    finally:
        conn.close()


def _public(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "job_id": row["job_id"], "capability": row["capability"],
        "state": row["state"], "attempt": row["attempt"],
        "max_attempts": row["max_attempts"], "worker_id": row["worker_id"],
        "lease_expires_at": row["lease_expires_at"],
        "output_ref": row["output_ref"], "error_code": row["error_code"],
        "created_at": row["created_at"], "updated_at": row["updated_at"],
    }


def create_job(*, user_id: str, idempotency_key: str, capability: str,
               payload: dict[str, Any], max_attempts: int = 3) -> dict[str, Any]:
    """Create once per user/key; replays return the original job, mismatches conflict."""
    if not user_id or len(user_id) > 128:
        raise ValueError("Invalid user_id")
    if not idempotency_key or len(idempotency_key) > 200:
        raise ValueError("Invalid idempotency_key")
    if not capability or len(capability) > 80:
        raise ValueError("Invalid capability")
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    if not 1 <= int(max_attempts) <= 10:
        raise ValueError("max_attempts must be between 1 and 10")
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256((capability + "\0" + encoded).encode()).hexdigest()
    now, job_id = _stamp(), str(uuid.uuid4())
    with _db() as db:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute(
            "SELECT * FROM jobs WHERE user_id=? AND idempotency_key=?",
            (user_id, idempotency_key),
        ).fetchone()
        if existing:
            db.execute("COMMIT")
            if existing["request_hash"] != digest:
                raise ValueError("Idempotency key was already used for a different request")
            return _public(existing)
        db.execute("""INSERT INTO jobs(job_id,user_id,idempotency_key,request_hash,
            capability,payload,state,max_attempts,created_at,updated_at)
            VALUES(?,?,?,?,?,?,'queued',?,?,?)""",
            (job_id, user_id, idempotency_key, digest, capability, encoded,
             int(max_attempts), now, now))
        row = db.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        db.execute("COMMIT")
        return _public(row)


def claim_job(*, worker_id: str, capabilities: list[str], lease_seconds: int = 120) -> dict[str, Any] | None:
    """Atomically claim the oldest compatible job and return a one-time lease token."""
    if not worker_id or not capabilities:
        raise ValueError("worker_id and capabilities are required")
    if not 10 <= int(lease_seconds) <= 3600:
        raise ValueError("lease_seconds must be between 10 and 3600")
    now_dt, now = _now(), _stamp()
    expires = _stamp(now_dt + timedelta(seconds=int(lease_seconds)))
    token = secrets.token_urlsafe(32)
    with _db() as db:
        db.execute("BEGIN IMMEDIATE")
        # Expired leases are retried only within the bounded attempt budget.
        expired = db.execute(
            "SELECT job_id,attempt,max_attempts FROM jobs "
            "WHERE state IN ('leased','running') AND lease_expires_at<=?",
            (now,),
        ).fetchall()
        for row in expired:
            state = "queued" if row["attempt"] < row["max_attempts"] else "failed"
            db.execute("""UPDATE jobs SET state=?,worker_id=NULL,lease_token_hash=NULL,
                lease_expires_at=NULL,error_code='lease_expired',updated_at=? WHERE job_id=?""",
                (state, now, row["job_id"]))
        placeholders = ",".join("?" for _ in capabilities)
        row = db.execute(
            f"SELECT * FROM jobs WHERE state='queued' AND capability IN ({placeholders}) "
            "AND attempt<max_attempts ORDER BY created_at,job_id LIMIT 1",
            tuple(capabilities),
        ).fetchone()
        if row is None:
            db.execute("COMMIT")
            return None
        db.execute("""UPDATE jobs SET state='leased',attempt=attempt+1,worker_id=?,
            lease_token_hash=?,lease_expires_at=?,updated_at=? WHERE job_id=? AND state='queued'""",
            (worker_id, hashlib.sha256(token.encode()).hexdigest(), expires, now, row["job_id"]))
        claimed = db.execute("SELECT * FROM jobs WHERE job_id=?", (row["job_id"],)).fetchone()
        db.execute("COMMIT")
        result = _public(claimed)
        result["lease_token"] = token
        result["payload"] = json.loads(claimed["payload"])
        return result


def _owned_job(db, job_id: str, worker_id: str, lease_token: str):
    row = db.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
    if not row:
        raise KeyError("Job not found")
    supplied = hashlib.sha256(str(lease_token).encode()).hexdigest()
    if (row["worker_id"] != worker_id or not row["lease_token_hash"]
            or not secrets.compare_digest(row["lease_token_hash"], supplied)
            or not row["lease_expires_at"] or row["lease_expires_at"] <= _stamp()):
        raise PermissionError("Lease is invalid, expired, or owned by another worker")
    return row


def start_job(*, job_id: str, worker_id: str, lease_token: str) -> dict[str, Any]:
    with _db() as db:
        db.execute("BEGIN IMMEDIATE")
        row = _owned_job(db, job_id, worker_id, lease_token)
        if row["state"] == "running":
            db.execute("COMMIT")
            return _public(row)
        if row["state"] != "leased":
            db.execute("ROLLBACK")
            raise ValueError("Only leased jobs can start")
        now = _stamp()
        db.execute("UPDATE jobs SET state='running',updated_at=? WHERE job_id=?", (now, job_id))
        updated = db.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        db.execute("COMMIT")
        return _public(updated)


def finish_job(*, job_id: str, worker_id: str, lease_token: str,
               output_ref: str | None = None, error_code: str | None = None,
               retryable: bool = False) -> dict[str, Any]:
    """Complete a lease exactly once; retryable failures requeue within max_attempts."""
    if bool(output_ref) == bool(error_code):
        raise ValueError("Provide exactly one of output_ref or error_code")
    with _db() as db:
        db.execute("BEGIN IMMEDIATE")
        row = _owned_job(db, job_id, worker_id, lease_token)
        if row["state"] not in {"leased", "running"}:
            db.execute("ROLLBACK")
            raise ValueError("Job is not active")
        succeeded = bool(output_ref)
        retry = bool(retryable and not succeeded and row["attempt"] < row["max_attempts"])
        state = "succeeded" if succeeded else ("queued" if retry else "failed")
        now = _stamp()
        db.execute("""UPDATE jobs SET state=?,output_ref=?,error_code=?,worker_id=?,
            lease_token_hash=NULL,lease_expires_at=NULL,updated_at=? WHERE job_id=?""",
            (state, output_ref, None if succeeded else error_code,
             None if retry else worker_id, now, job_id))
        updated = db.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        db.execute("COMMIT")
        return _public(updated)


def get_job(*, job_id: str, user_id: str) -> dict[str, Any]:
    with _db() as db:
        row = db.execute("SELECT * FROM jobs WHERE job_id=? AND user_id=?", (job_id, user_id)).fetchone()
        if not row:
            raise KeyError("Job not found")
        return _public(row)

def renew_lease(*, job_id: str, worker_id: str, lease_token: str,
                lease_seconds: int = 120) -> dict[str, Any]:
    """Extend an active worker lease without changing its ownership token."""
    if not 10 <= int(lease_seconds) <= 3600:
        raise ValueError("lease_seconds must be between 10 and 3600")
    now_dt = _now()
    with _db() as db:
        db.execute("BEGIN IMMEDIATE")
        row = _owned_job(db, job_id, worker_id, lease_token)
        if row["state"] not in {"leased", "running"}:
            db.execute("ROLLBACK")
            raise ValueError("Only active jobs can renew a lease")
        expires = _stamp(now_dt + timedelta(seconds=int(lease_seconds)))
        db.execute("UPDATE jobs SET lease_expires_at=?,updated_at=? WHERE job_id=?",
                   (expires, _stamp(now_dt), job_id))
        updated = db.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        db.execute("COMMIT")
        return _public(updated)
