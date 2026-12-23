import io
import os
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import media_worker


def make_png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (320, 240), (30, 120, 210)).save(buffer, format="PNG")
    return buffer.getvalue()


def make_wav() -> bytes:
    buffer = io.BytesIO()
    sample_rate = 16000
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(sample_rate)
        samples = [int(5000 * __import__("math").sin(2 * __import__("math").pi * 440 * n / sample_rate))
                   for n in range(sample_rate)]
        audio.writeframes(b"".join(struct.pack("<h", sample) for sample in samples))
    return buffer.getvalue()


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

    def test_authenticated_shorts_request_produces_real_mp4(self):
        response = self.client.post(
            "/api/shorts/render",
            headers={"Authorization": "Bearer test-worker-secret"},
            data={"aspect": "9:16", "seconds_per_image": "1"},
            files=[("images", ("sample.png", make_png(), "image/png"))],
        )
        self.assertEqual(response.status_code, 200, response.text[:500])
        self.assertEqual(response.headers["content-type"], "video/mp4")
        self.assertTrue(response.content.startswith(b"\x00\x00\x00"))
        with tempfile.NamedTemporaryFile(suffix=".mp4") as output:
            output.write(response.content)
            output.flush()
            import subprocess
            probe = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=format_name,duration",
                 "-of", "default=noprint_wrappers=1", output.name],
                capture_output=True, text=True, check=True, timeout=20,
            )
            self.assertIn("format_name=mov,mp4", probe.stdout)
            self.assertGreater(float(next(line.split("=", 1)[1] for line in probe.stdout.splitlines()
                                           if line.startswith("duration="))), 0)

    def test_authenticated_voice_effect_request_produces_real_mp3(self):
        response = self.client.post(
            "/api/change-voice",
            headers={"Authorization": "Bearer test-worker-secret"},
            data={"voice_type": "رجل", "accent": "مصري"},
            files={"audio": ("sample.wav", make_wav(), "audio/wav")},
        )
        self.assertEqual(response.status_code, 200, response.text[:500])
        self.assertEqual(response.headers["content-type"], "audio/mpeg")
        self.assertTrue(response.content.startswith(b"ID3") or response.content[:2] in {b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"})
        with tempfile.NamedTemporaryFile(suffix=".mp3") as output:
            output.write(response.content)
            output.flush()
            import subprocess
            probe = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "stream=codec_name",
                 "-of", "default=noprint_wrappers=1", output.name],
                capture_output=True, text=True, check=True, timeout=20,
            )
            self.assertIn("codec_name=mp3", probe.stdout)


if __name__ == "__main__":
    unittest.main()
