import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import worker_pool
import worker_registry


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

    def _payload(self, **overrides):
        payload = {
            "name": "face-worker-1",
            "url": "https://worker.example",
            "api_key": "worker-api-secret",
            "daily_jobs": 7,
            "capabilities": ["faceswap-image", "faceswap-video"],
        }
        payload.update(overrides)
        return payload

    def test_register_heartbeat_and_capability_routing(self):
        with self.assertRaises(PermissionError):
            worker_registry.register_worker(self._payload(), "wrong-token")
        result = worker_registry.register_worker(
            self._payload(), "test-registration-secret"
        )
        self.assertTrue(result["registered"])
        self.assertEqual(
            len(worker_registry.registered_workers("faceswap-image")), 1
        )
        self.assertEqual(worker_registry.registered_workers("songs"), [])
        self.assertEqual(
            worker_registry.heartbeat_worker(
                "face-worker-1", "test-registration-secret"
            )["heartbeat"],
            "accepted",
        )
        status = worker_registry.registry_status()
        self.assertEqual(status["registered"], 1)
        self.assertEqual(status["online"], 1)

    def test_dynamic_worker_joins_pool_without_static_json(self):
        os.environ.pop("WORKERS_JSON", None)
        worker_registry.register_worker(
            self._payload(
                name="voice-worker",
                url="https://voice.example",
                daily_jobs=4,
                capabilities=["voice"],
            ),
            "test-registration-secret",
        )
        self.assertEqual(worker_pool._workers("voice")[0]["name"], "voice-worker")
        self.assertEqual(worker_pool._workers("faceswap-image"), [])

    def test_rejects_insecure_or_local_worker_urls(self):
        for url in (
            "http://worker.example",
            "https://localhost",
            "https://worker.local",
            "https://127.0.0.1",
            "https://10.0.0.8",
            "https://192.168.1.20",
            "https://169.254.1.2",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    worker_registry.register_worker(
                        self._payload(url=url), "test-registration-secret"
                    )

    def test_rejects_unknown_or_malformed_capabilities(self):
        for capabilities in (
            ["anything"],
            ["voice", None],
            [],
            ["voice"] * 8,
        ):
            with self.subTest(capabilities=capabilities):
                with self.assertRaises(ValueError):
                    worker_registry.register_worker(
                        self._payload(capabilities=capabilities),
                        "test-registration-secret",
                    )

    def test_rejects_malformed_quota_and_header_injection(self):
        for daily_jobs in ("many", None, 0, -1, 10001):
            with self.subTest(daily_jobs=daily_jobs):
                with self.assertRaises(ValueError):
                    worker_registry.register_worker(
                        self._payload(daily_jobs=daily_jobs),
                        "test-registration-secret",
                    )
        with self.assertRaises(ValueError):
            worker_registry.register_worker(
                self._payload(api_key="worker-key\r\nInjected: yes"),
                "test-registration-secret",
            )

    def test_stale_worker_is_removed_from_live_pool(self):
        worker_registry.register_worker(
            self._payload(
                name="temporary-worker",
                url="https://temporary.example",
            ),
            "test-registration-secret",
        )
        with worker_registry._connect() as db:
            db.execute(
                "UPDATE worker_registry SET last_seen=? WHERE name=?",
                ("2000-01-01T00:00:00+00:00", "temporary-worker"),
            )
        self.assertEqual(worker_registry.registered_workers("faceswap-image"), [])
        self.assertEqual(worker_registry.registry_status()["online"], 0)

    def test_registry_status_never_exposes_worker_api_keys(self):
        worker_registry.register_worker(
            self._payload(
                name="secret-worker",
                url="https://secret.example",
                api_key="must-not-leak-this-secret",
            ),
            "test-registration-secret",
        )
        status = worker_registry.registry_status()
        self.assertEqual(status["registered"], 1)
        self.assertNotIn("api_key", status["workers"][0])
        self.assertNotIn("must-not-leak-this-secret", repr(status))

    def test_registered_worker_requires_a_finite_daily_quota(self):
        with self.assertRaises(ValueError):
            worker_registry.register_worker(
                self._payload(daily_jobs=0), "test-registration-secret"
            )

    def test_invalid_heartbeat_ttl_uses_safe_default(self):
        worker_registry.register_worker(
            self._payload(), "test-registration-secret"
        )
        os.environ["WORKER_HEARTBEAT_TTL_SECONDS"] = "not-an-integer"
        status = worker_registry.registry_status()
        self.assertEqual(status["heartbeat_ttl_seconds"], 180)
        self.assertEqual(status["online"], 1)
        self.assertEqual(len(worker_registry.registered_workers()), 1)


    def test_registry_database_connection_applies_busy_timeout(self):
        with worker_registry._connect() as db:
            self.assertEqual(db.execute("PRAGMA busy_timeout").fetchone()[0], 30000)


    def test_registry_commits_successful_writes_between_connections(self):
        worker_registry.register_worker(
            self._payload(), "test-registration-secret"
        )
        with worker_registry._connect() as db:
            row = db.execute(
                "SELECT name FROM worker_registry WHERE name=?",
                ("face-worker-1",),
            ).fetchone()
        self.assertEqual(row[0], "face-worker-1")



    def test_expired_worker_recovers_after_authenticated_heartbeat(self):
        worker_registry.register_worker(
            self._payload(name="recoverable-worker", url="https://recoverable.example"),
            "test-registration-secret",
        )
        with worker_registry._connect() as db:
            db.execute(
                "UPDATE worker_registry SET last_seen=? WHERE name=?",
                ("2000-01-01T00:00:00+00:00", "recoverable-worker"),
            )

        self.assertEqual(worker_registry.registered_workers("faceswap-image"), [])
        with self.assertRaises(PermissionError):
            worker_registry.heartbeat_worker("recoverable-worker", "wrong-token")
        self.assertEqual(worker_registry.registered_workers("faceswap-image"), [])

        worker_registry.heartbeat_worker(
            "recoverable-worker", "test-registration-secret"
        )
        workers = worker_registry.registered_workers("faceswap-image")
        self.assertEqual([item["name"] for item in workers], ["recoverable-worker"])
        self.assertEqual(worker_registry.registry_status()["online"], 1)


if __name__ == "__main__":
    unittest.main()
