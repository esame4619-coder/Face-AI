import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import job_manager


def setup_db(tmp_path, monkeypatch):
    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "jobs.sqlite3"))


def test_idempotent_create_and_payload_conflict(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    first = job_manager.create_job(user_id="u1", idempotency_key="k1",
                                   capability="enhance", payload={"file": "ref"})
    replay = job_manager.create_job(user_id="u1", idempotency_key="k1",
                                    capability="enhance", payload={"file": "ref"})
    assert replay["job_id"] == first["job_id"]
    with pytest.raises(ValueError, match="different request"):
        job_manager.create_job(user_id="u1", idempotency_key="k1",
                                capability="voice", payload={"file": "ref"})


def test_claim_start_finish_and_user_isolation(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    job = job_manager.create_job(user_id="u1", idempotency_key="k2",
                                 capability="enhance", payload={"input": "x"})
    assert job_manager.claim_job(worker_id="voice-1", capabilities=["voice"]) is None
    claim = job_manager.claim_job(worker_id="image-1", capabilities=["enhance"])
    assert claim["job_id"] == job["job_id"]
    assert job_manager.start_job(job_id=job["job_id"], worker_id="image-1",
                                 lease_token=claim["lease_token"])["state"] == "running"
    done = job_manager.finish_job(job_id=job["job_id"], worker_id="image-1",
                                  lease_token=claim["lease_token"], output_ref="out/1")
    assert done["state"] == "succeeded"
    assert job_manager.get_job(job_id=job["job_id"], user_id="u1")["output_ref"] == "out/1"
    with pytest.raises(KeyError):
        job_manager.get_job(job_id=job["job_id"], user_id="u2")


def test_lease_token_is_bound_to_worker_and_job(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    job_manager.create_job(user_id="u", idempotency_key="k", capability="voice", payload={})
    claim = job_manager.claim_job(worker_id="worker-a", capabilities=["voice"])
    with pytest.raises(PermissionError):
        job_manager.start_job(job_id=claim["job_id"], worker_id="worker-b",
                              lease_token=claim["lease_token"])


def test_retryable_failure_requeues_but_is_bounded(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    job = job_manager.create_job(user_id="u", idempotency_key="k", capability="voice",
                                 payload={}, max_attempts=2)
    one = job_manager.claim_job(worker_id="w1", capabilities=["voice"])
    retry = job_manager.finish_job(job_id=job["job_id"], worker_id="w1",
                                   lease_token=one["lease_token"], error_code="temporary",
                                   retryable=True)
    assert retry["state"] == "queued"
    two = job_manager.claim_job(worker_id="w2", capabilities=["voice"])
    failed = job_manager.finish_job(job_id=job["job_id"], worker_id="w2",
                                    lease_token=two["lease_token"], error_code="temporary",
                                    retryable=True)
    assert failed["state"] == "failed"
    assert failed["attempt"] == 2


def test_expired_lease_is_requeued_and_old_token_rejected(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    job = job_manager.create_job(user_id="u", idempotency_key="k", capability="shorts",
                                 payload={})
    old = job_manager.claim_job(worker_id="w1", capabilities=["shorts"])
    with job_manager._db() as db:
        db.execute("UPDATE jobs SET lease_expires_at='2000-01-01T00:00:00+00:00' WHERE job_id=?",
                   (job["job_id"],))
    new = job_manager.claim_job(worker_id="w2", capabilities=["shorts"])
    assert new["job_id"] == job["job_id"]
    with pytest.raises(PermissionError):
        job_manager.start_job(job_id=job["job_id"], worker_id="w1",
                              lease_token=old["lease_token"])


def test_concurrent_claims_never_lease_same_job_twice(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    for i in range(12):
        job_manager.create_job(user_id="u", idempotency_key=f"k{i}",
                               capability="enhance", payload={"n": i})
    def claim(i):
        return job_manager.claim_job(worker_id=f"worker-{i}", capabilities=["enhance"])
    with ThreadPoolExecutor(max_workers=12) as pool:
        claims = list(pool.map(claim, range(12)))
    ids = [item["job_id"] for item in claims if item]
    assert len(ids) == 12
    assert len(set(ids)) == 12


def test_lease_expiry_exhausts_attempt_budget(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    job = job_manager.create_job(user_id="u", idempotency_key="k", capability="enhance",
                                 payload={}, max_attempts=1)
    claim = job_manager.claim_job(worker_id="w", capabilities=["enhance"])
    with job_manager._db() as db:
        db.execute("UPDATE jobs SET lease_expires_at='2000-01-01T00:00:00+00:00' WHERE job_id=?",
                   (job["job_id"],))
    assert job_manager.claim_job(worker_id="w2", capabilities=["enhance"]) is None
    assert job_manager.get_job(job_id=job["job_id"], user_id="u")["state"] == "failed"

def test_lease_renewal_extends_active_claim(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    job = job_manager.create_job(user_id="u", idempotency_key="renew", capability="voice", payload={})
    claim = job_manager.claim_job(worker_id="worker", capabilities=["voice"], lease_seconds=30)
    renewed = job_manager.renew_lease(job_id=job["job_id"], worker_id="worker",
                                      lease_token=claim["lease_token"], lease_seconds=300)
    assert renewed["state"] == "leased"
    assert renewed["lease_expires_at"] > claim["lease_expires_at"]
    with pytest.raises(PermissionError):
        job_manager.renew_lease(job_id=job["job_id"], worker_id="other",
                                 lease_token=claim["lease_token"])


def test_lease_renewal_rejects_invalid_duration(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="lease_seconds"):
        job_manager.renew_lease(job_id="missing", worker_id="worker",
                                 lease_token="token", lease_seconds=2)
