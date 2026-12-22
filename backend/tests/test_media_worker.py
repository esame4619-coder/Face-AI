import io
from pathlib import Path
import sys

from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import media_worker


def _png():
    output = io.BytesIO()
    Image.new("RGB", (16, 16), "white").save(output, format="PNG")
    return output.getvalue()


def test_media_worker_requires_worker_key(monkeypatch):
    monkeypatch.setenv("WORKER_API_KEY", "test-worker-secret")
    client = TestClient(media_worker.app)
    response = client.post(
        "/api/shorts/render",
        files=[("images", ("frame.png", _png(), "image/png"))],
        data={"aspect": "9:16", "seconds_per_image": "2"},
    )
    assert response.status_code == 401


def test_shorts_worker_returns_real_renderer_bytes(monkeypatch):
    monkeypatch.setenv("WORKER_API_KEY", "test-worker-secret")
    monkeypatch.setattr(media_worker, "render_slideshow", lambda *args: b"mock-mp4-output")
    client = TestClient(media_worker.app)
    response = client.post(
        "/api/shorts/render",
        headers={"Authorization": "Bearer test-worker-secret"},
        files=[("images", ("frame.png", _png(), "image/png"))],
        data={"aspect": "9:16", "seconds_per_image": "2"},
    )
    assert response.status_code == 200
    assert response.content == b"mock-mp4-output"
    assert response.headers["content-type"] == "video/mp4"
    assert response.headers["x-video-engine"] == "FFmpeg-Shorts-Assembler"


def test_voice_effect_worker_validates_and_returns_mp3(monkeypatch, tmp_path):
    monkeypatch.setenv("WORKER_API_KEY", "test-worker-secret")
    monkeypatch.setattr(media_worker, "inspect_audio", lambda _data: None)

    class Completed:
        returncode = 0
        stderr = ""

    def fake_run(command, **_kwargs):
        Path(command[-1]).write_bytes(b"mock-mp3-output")
        return Completed()

    monkeypatch.setattr(media_worker.subprocess, "run", fake_run)
    client = TestClient(media_worker.app)
    response = client.post(
        "/api/change-voice",
        headers={"Authorization": "Bearer test-worker-secret"},
        files={"audio": ("voice.wav", b"mock-input-audio", "audio/wav")},
        data={"voice_type": "رجل", "accent": "مصري"},
    )
    assert response.status_code == 200
    assert response.content == b"mock-mp3-output"
    assert response.headers["content-type"] == "audio/mpeg"


def test_voice_effect_worker_rejects_unsupported_voice_category(monkeypatch):
    monkeypatch.setenv("WORKER_API_KEY", "test-worker-secret")
    client = TestClient(media_worker.app)
    response = client.post(
        "/api/change-voice",
        headers={"Authorization": "Bearer test-worker-secret"},
        files={"audio": ("voice.wav", b"input", "audio/wav")},
        data={"voice_type": "robot", "accent": "مصري"},
    )
    assert response.status_code == 400
