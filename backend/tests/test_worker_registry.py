import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import worker_registry
import worker_pool


class WorkerRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {
            "POOL_DB_PATH": str(Path(self.temp.name) / "registry.sqlite3"),
            "WORKER_REGISTRATION_TOKEN": "test-registration-secret",
            "WORKER_HEARTBEAT_TTL_SECONDS": "180",
        })
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def test_register_heartbeat_and_capability_routing(self):
        payload = {
            "name": "face-worker-1",
            "url": "https://worker.example",
            "api_key": "worker-api-secret",
            "daily_jobs": 7,
            "capabilities": ["faceswap-image", "faceswap-video"],
        }
        with self.assertRaises(PermissionError):
            worker_registry.register_worker(payload, "wrong-token")
        result = worker_registry.register_worker(payload, "test-registration-secret")
        self.assertTrue(result["registered"])
        self.assertEqual(len(worker_registry.registered_workers("faceswap-image")), 1)
        self.assertEqual(worker_registry.registered_workers("songs"), [])
        self.assertEqual(worker_registry.heartbeat_worker("face-worker-1", "test-registration-secret")["heartbeat"], "accepted")
        status = worker_registry.registry_status()
        self.assertEqual(status["registered"], 1)
        self.assertEqual(status["online"], 1)

    def test_dynamic_worker_joins_pool_without_static_json(self):
        os.environ.pop("WORKERS_JSON", None)
        worker_registry.register_worker({
            "name": "voice-worker",
            "url": "https://voice.example",
            "daily_jobs": 4,
            "capabilities": ["voice"],
        }, "test-registration-secret")
        self.assertEqual(worker_pool._workers("voice")[0]["name"], "voice-worker")
        self.assertEqual(worker_pool._workers("faceswap-image"), [])

    def test_rejects_http_and_unknown_capability(self):
        base = {"name": "bad-worker", "daily_jobs": 1, "capabilities": ["faceswap-image"]}
        with self.assertRaises(ValueError):
            worker_registry.register_worker({**base, "url": "http://worker.example"}, "test-registration-secret")
        with self.assertRaises(ValueError):
            worker_registry.register_worker({**base, "url": "https://worker.example", "capabilities": ["anything"]}, "test-registration-secret")


    def test_stale_worker_is_removed_from_live_pool(self):
        os.environ["WORKER_HEARTBEAT_TTL_SECONDS"] = "30"
        worker_registry.register_worker({
            "name": "temporary-worker",
            "url": "https://temporary.example",
            "daily_jobs": 7,
            "capabilities": ["faceswap-image"],
        }, "test-registration-secret")
        with worker_registry._connect() as db:
            db.execute("UPDATE worker_registry SET last_seen=? WHERE name=?",
                       ("2000-01-01T00:00:00+00:00", "temporary-worker"))
        self.assertEqual(worker_registry.registered_workers("faceswap-image"), [])
        self.assertEqual(worker_registry.registry_status()["online"], 0)

    def test_registered_worker_requires_a_finite_daily_quota(self):
        with self.assertRaises(ValueError):
            worker_registry.register_worker({
                "name": "unlimited-worker",
                "url": "https://worker.example",
                "daily_jobs": 0,
                "capabilities": ["faceswap-image"],
            }, "test-registration-secret")


    def test_heartbeat_reactivates_worker_after_ttl_expiry(self):
        os.environ["WORKER_HEARTBEAT_TTL_SECONDS"] = "30"
        worker_registry.register_worker({
            "name": "recovering-worker",
            "url": "https://recovering.example",
            "daily_jobs": 5,
            "capabilities": ["faceswap-image"],
        }, "test-registration-secret")

        with worker_registry._connect() as db:
            db.execute(
                "UPDATE worker_registry SET last_seen=? WHERE name=?",
                ("2000-01-01T00:00:00+00:00", "recovering-worker"),
            )

        self.assertEqual(worker_registry.registered_workers("faceswap-image"), [])
        self.assertEqual(worker_registry.registry_status()["online"], 0)

        worker_registry.heartbeat_worker("recovering-worker", "test-registration-secret")

        workers = worker_registry.registered_workers("faceswap-image")
        self.assertEqual([worker["name"] for worker in workers], ["recovering-worker"])
        self.assertEqual(worker_registry.registry_status()["online"], 1)



if __name__ == "__main__":
    unittest.main()

    def test_registry_status_never_exposes_worker_api_keys(self):
        worker_registry.register_worker({
            "name": "secret-worker",
            "url": "https://worker.example",
            "api_key": "must-not-leak-this-secret",
            "daily_jobs": 7,
            "capabilities": ["faceswap-image"],
        }, "test-registration-secret")

        status = worker_registry.registry_status()
        self.assertEqual(status["registered"], 1)
        self.assertNotIn("api_key", status["workers"][0])
        self.assertNotIn("must-not-leak-this-secret", repr(status))
