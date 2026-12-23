import io
import os
import sys
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import media_worker


class PersistentMediaWorkerTests(unittest.TestCase):
    def setUp(self):
        self.old_key = media_worker.WORKER_API_KEY
        media_worker.WORKER_API_KEY = "test-worker-secret"
        self.client = TestClient(media_worker.app)

    def tearDown(self):
        self.client.close()
        media_worker.WORKER_API_KEY = self.old_key

    def test_health_reports_ffmpeg_capabilities(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["engine"], "FFmpeg-Media-Worker")
        self.assertEqual(payload["capabilities"], ["voice-effects", "shorts"])
        self.assertIn(payload["status"], {"online", "offline"})

    def test_voice_endpoint_rejects_missing_worker_auth(self):
        response = self.client.post(
            "/api/change-voice",
            data={"voice_type": "رجل", "accent": "مصري"},
            files={"audio": ("empty.wav", b"", "audio/wav")},
        )
        self.assertEqual(response.status_code, 401)

    def test_shorts_endpoint_rejects_missing_worker_auth(self):
        response = self.client.post(
            "/api/shorts/render",
            files=[("images", ("image.png", b"not-an-image", "image/png"))],
        )
        self.assertEqual(response.status_code, 401)

    def test_worker_api_key_is_required_even_when_env_is_empty(self):
        media_worker.WORKER_API_KEY = ""
        response = self.client.post(
            "/api/shorts/render",
            files=[("images", ("image.png", b"not-an-image", "image/png"))],
        )
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
