"""Real FFmpeg integration checks for the user-facing media endpoints.

These tests execute the actual encoders and validate the returned containers with
ffprobe; they do not mock the processing functions or substitute fake bytes.
"""
import io
import json
import math
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main


pytestmark = pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
    reason="FFmpeg and ffprobe are required for real media integration tests",
)
client = TestClient(main.app)


def _wav_bytes(duration: float = 1.0, sample_rate: int = 16000) -> bytes:
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        samples = (
            int(5000 * math.sin(2 * math.pi * 440 * index / sample_rate))
            for index in range(int(duration * sample_rate))
        )
        wav.writeframes(b"".join(struct.pack("<h", value) for value in samples))
    return output.getvalue()


def _png_bytes() -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (160, 90), (45, 90, 135)).save(output, format="PNG")
    return output.getvalue()


def _probe_streams(data: bytes, suffix: str) -> list[dict]:
    with tempfile.NamedTemporaryFile(suffix=suffix) as media:
        media.write(data)
        media.flush()
        result = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries",
                "stream=codec_type,codec_name", "-of", "json", media.name,
            ],
            capture_output=True, text=True, timeout=20, check=True,
        )
    return json.loads(result.stdout)["streams"]


def test_change_voice_endpoint_runs_real_ffmpeg_and_returns_decodable_audio():
    response = client.post(
        "/api/change-voice",
        data={"voice_type": "امرأة", "accent": "مصري"},
        files={"audio": ("sample.wav", _wav_bytes(), "audio/wav")},
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("audio/mpeg")
    assert len(response.content) > 1000
    streams = _probe_streams(response.content, ".mp3")
    assert any(stream["codec_type"] == "audio" for stream in streams)


def test_shorts_endpoint_runs_real_ffmpeg_and_returns_video_with_original_audio():
    response = client.post(
        "/api/shorts/render",
        data={"aspect": "9:16", "seconds_per_image": "1"},
        files=[
            ("images", ("frame.png", _png_bytes(), "image/png")),
            ("audio", ("narration.wav", _wav_bytes(), "audio/wav")),
        ],
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("video/mp4")
    assert response.content[4:8] == b"ftyp"
    streams = _probe_streams(response.content, ".mp4")
    assert any(stream["codec_type"] == "video" for stream in streams)
    assert any(stream["codec_type"] == "audio" for stream in streams)
