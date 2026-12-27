import asyncio
from io import BytesIO
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image
from starlette.datastructures import Headers, UploadFile
import pytest

import main
from worker_pool import _try_reserve_job, _used_today


client = TestClient(main.app)


def make_png():
    buffer = BytesIO()
    Image.new("RGB", (32, 24), (120, 80, 40)).save(buffer, format="PNG")
    return buffer.getvalue()


def test_health_reports_engine_state(monkeypatch):
    monkeypatch.setattr(main.face_swap_engine, "is_available", lambda: False)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "online"
    assert response.json()["engine_available"] is False


def test_health_reports_dynamically_registered_worker_pool(monkeypatch):
    monkeypatch.setattr(main, "has_workers", lambda: True)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["worker_pool_configured"] is True


def test_health_stays_online_when_worker_configuration_is_malformed(monkeypatch):
    monkeypatch.setenv("WORKERS_JSON", "{invalid-json")
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "online"
    assert response.json()["worker_pool_configured"] is False


def test_enhance_returns_png():
    response = client.post(
        "/api/enhance",
        files={"image": ("input.png", make_png(), "image/png")},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/png")
    result = Image.open(BytesIO(response.content))
    assert result.format == "PNG"
    assert result.size == (64, 48)


def test_enhance_rejects_non_image():
    response = client.post(
        "/api/enhance",
        files={"image": ("input.txt", b"not an image", "text/plain")},
    )
    assert response.status_code == 400



def test_enhance_dispatches_to_worker_pool_when_configured(monkeypatch):
    monkeypatch.setenv("WORKERS_JSON", '[{"name":"worker-a","url":"https://worker.example"}]')
    async def fake_dispatch(data):
        assert Image.open(BytesIO(data)).format == "PNG"
        return make_png(), "worker-a", "EDSR-x2"
    monkeypatch.setattr(main, "dispatch_enhance", fake_dispatch)
    response = client.post(
        "/api/enhance",
        files={"image": ("input.png", make_png(), "image/png")},
    )
    assert response.status_code == 200
    assert response.headers["X-Worker-Name"] == "worker-a"
    assert response.headers["X-Enhancement-Engine"] == "EDSR-x2"


def test_enhance_reports_unavailable_worker_pool(monkeypatch):
    monkeypatch.setenv("WORKERS_JSON", '[{"name":"worker-a","url":"https://worker.example"}]')
    async def fail_dispatch(_data):
        raise RuntimeError("worker offline")
    monkeypatch.setattr(main, "dispatch_enhance", fail_dispatch)
    response = client.post(
        "/api/enhance",
        files={"image": ("input.png", make_png(), "image/png")},
    )
    assert response.status_code == 503


def test_faceswap_returns_service_unavailable_without_engine(monkeypatch):
    monkeypatch.setattr(main.face_swap_engine, "is_available", lambda: False)
    png = make_png()
    response = client.post(
        "/api/faceswap",
        files={
            "source": ("source.png", png, "image/png"),
            "target": ("target.png", png, "image/png"),
        },
    )
    assert response.status_code == 503
    assert "FaceFusion" in response.json()["detail"]



def test_validate_image_rejects_excessive_dimensions(monkeypatch):
    class OversizedImage:
        size = (5001, 5000)

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def verify(self):
            return None

    monkeypatch.setattr(main.Image, "open", lambda *_args, **_kwargs: OversizedImage())
    upload = UploadFile(
        filename="large.png",
        file=BytesIO(b"image-data"),
        headers=Headers({"content-type": "image/png"}),
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(main.validate_image(upload))

    assert error.value.status_code == 413
    assert "dimensions" in error.value.detail


def test_validate_image_rejects_file_over_limit(monkeypatch):
    monkeypatch.setattr(main, "MAX_FILE_SIZE", 8)
    upload = UploadFile(
        filename="large.png",
        file=BytesIO(b"0123456789"),
        headers=Headers({"content-type": "image/png"}),
    )
    with pytest.raises(HTTPException) as error:
        asyncio.run(main.validate_image(upload))
    assert error.value.status_code == 413


def test_worker_registration_and_heartbeat_api_contract(tmp_path, monkeypatch):
    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "api-registry.sqlite3"))
    monkeypatch.setenv("WORKER_REGISTRATION_TOKEN", "registration-secret")
    payload = {
        "name": "api-worker",
        "url": "https://worker.example",
        "daily_jobs": 5,
        "capabilities": ["faceswap-image"],
    }

    denied = client.post("/pool/register", json=payload)
    assert denied.status_code == 401

    registered = client.post(
        "/pool/register",
        json=payload,
        headers={"X-Worker-Registration-Token": "registration-secret"},
    )
    assert registered.status_code == 200
    assert registered.json()["registered"] is True

    heartbeat = client.post(
        "/pool/workers/api-worker/heartbeat",
        headers={"X-Worker-Registration-Token": "registration-secret"},
    )
    assert heartbeat.status_code == 200
    assert heartbeat.json()["heartbeat"] == "accepted"

    status = client.get("/pool/registry")
    assert status.status_code == 200
    assert status.json()["registered"] == 1
    assert status.json()["online"] == 1


def test_worker_registration_rejects_invalid_capability(tmp_path, monkeypatch):
    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "invalid-registry.sqlite3"))
    monkeypatch.setenv("WORKER_REGISTRATION_TOKEN", "registration-secret")
    response = client.post(
        "/pool/register",
        json={
            "name": "bad-worker",
            "url": "https://worker.example",
            "daily_jobs": 5,
            "capabilities": ["unknown-engine"],
        },
        headers={"X-Worker-Registration-Token": "registration-secret"},
    )
    assert response.status_code == 400


def test_pool_status_requires_api_key_when_configured(monkeypatch):
    monkeypatch.setenv("API_KEY", "private-test-key")
    response = client.get("/pool/status")
    assert response.status_code == 401


def test_pool_status_accepts_correct_api_key_when_configured(monkeypatch):
    async def fake_pool_status():
        return {"workers": []}
    monkeypatch.setenv("API_KEY", "private-test-key")
    monkeypatch.setattr(main, "pool_status", fake_pool_status)
    response = client.get(
        "/pool/status",
        headers={"Authorization": "Bearer private-test-key"},
    )
    assert response.status_code == 200
    assert response.json() == {"workers": []}


def test_worker_quota_reservation_is_persisted(tmp_path, monkeypatch):
    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "usage.sqlite3"))
    assert _try_reserve_job("worker-a", 1) is True
    assert _used_today("worker-a") == 1
    assert _try_reserve_job("worker-a", 1) is False
    assert _used_today("worker-a") == 1


def test_video_face_detection_returns_local_face_choices(monkeypatch):
    monkeypatch.delenv("WORKERS_JSON", raising=False)
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.setattr(main, "inspect_video", lambda _data: 4.2)

    def fake_detect(data):
        assert data == b"valid-video"
        return {
            "reference_frame_number": 42,
            "reference_time_seconds": 1.68,
            "faces": [{"image": "ZmFrZQ==", "score": 0.98}],
        }

    monkeypatch.setattr(main.face_swap_engine, "detect_video_faces", fake_detect)
    response = client.post(
        "/api/video-faces",
        files={"target_video": ("clip.mp4", b"valid-video", "video/mp4")},
    )
    assert response.status_code == 200
    assert response.json()["reference_frame_number"] == 42
    assert response.json()["reference_time_seconds"] == 1.68
    assert response.json()["faces"][0]["score"] == 0.98
    assert response.json()["worker"] == "local"


def test_video_face_detection_rejects_wrong_content_type():
    response = client.post(
        "/api/video-faces",
        files={"target_video": ("clip.avi", b"video", "video/x-msvideo")},
    )
    assert response.status_code == 400


def test_video_face_detection_rejects_empty_video():
    response = client.post(
        "/api/video-faces",
        files={"target_video": ("clip.mp4", b"", "video/mp4")},
    )
    assert response.status_code == 400


def test_video_face_detection_enforces_upload_limit(monkeypatch):
    monkeypatch.setattr(main, "MAX_VIDEO_SIZE", 4)
    response = client.post(
        "/api/video-faces",
        files={"target_video": ("clip.mp4", b"12345", "video/mp4")},
    )
    assert response.status_code == 413


def test_video_face_detection_requires_api_key_when_configured(monkeypatch):
    monkeypatch.setenv("API_KEY", "video-secret")
    response = client.post(
        "/api/video-faces",
        files={"target_video": ("clip.mp4", b"video", "video/mp4")},
    )
    assert response.status_code == 401


def test_video_swap_forwards_selected_reference_to_worker(monkeypatch):
    monkeypatch.setenv("WORKERS_JSON", '[{"name":"worker-a","url":"https://worker.example"}]')
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.setattr(main, "inspect_video", lambda _data: 4.2)
    captured = {}

    async def fake_dispatch(source, video, frame_number, face_position):
        captured.update(
            source=source,
            video=video,
            frame_number=frame_number,
            face_position=face_position,
        )
        return b"processed-mp4", "worker-a"

    monkeypatch.setattr(main, "dispatch_video_faceswap", fake_dispatch)
    response = client.post(
        "/api/faceswap-video",
        data={"reference_frame_number": "42", "reference_face_position": "2"},
        files={
            "source": ("face.png", make_png(), "image/png"),
            "target_video": ("clip.mp4", b"valid-video", "video/mp4"),
        },
    )
    assert response.status_code == 200
    assert response.content == b"processed-mp4"
    assert response.headers["x-worker-name"] == "worker-a"
    assert captured["frame_number"] == 42
    assert captured["face_position"] == 2
    assert captured["video"] == b"valid-video"


def test_video_swap_rejects_negative_reference_values():
    response = client.post(
        "/api/faceswap-video",
        data={"reference_frame_number": "-1", "reference_face_position": "0"},
        files={
            "source": ("face.png", make_png(), "image/png"),
            "target_video": ("clip.mp4", b"valid-video", "video/mp4"),
        },
    )
    assert response.status_code == 422

def test_inspect_video_accepts_mp4_under_duration_limit(monkeypatch):
    monkeypatch.setattr(
        main.subprocess,
        "run",
        lambda *_args, **_kwargs: type(
            "ProbeResult", (), {"stdout": "duration=30.0\nformat_name=mov,mp4,m4a", "returncode": 0}
        )(),
    )
    assert main.inspect_video(b"video") == 30.0


def test_inspect_video_rejects_duration_over_limit(monkeypatch):
    monkeypatch.setattr(
        main.subprocess,
        "run",
        lambda *_args, **_kwargs: type(
            "ProbeResult", (), {"stdout": "duration=61.0\nformat_name=mov,mp4", "returncode": 0}
        )(),
    )
    with pytest.raises(HTTPException) as error:
        main.inspect_video(b"video")
    assert error.value.status_code == 400


def test_inspect_video_rejects_non_mp4_container(monkeypatch):
    monkeypatch.setattr(
        main.subprocess,
        "run",
        lambda *_args, **_kwargs: type(
            "ProbeResult", (), {"stdout": "duration=10.0\nformat_name=avi", "returncode": 0}
        )(),
    )
    with pytest.raises(HTTPException) as error:
        main.inspect_video(b"video")
    assert error.value.status_code == 400


def test_video_engine_uses_reference_selector_and_restores_audio(tmp_path, monkeypatch):
    engine = main.face_swap_engine
    facefusion_file = tmp_path / "facefusion.py"
    facefusion_file.write_text("# fake FaceFusion entrypoint")
    monkeypatch.setattr(engine, "facefusion_path", facefusion_file)
    monkeypatch.setattr(engine, "is_available", lambda: True)
    calls = []

    def fake_run(command, **_kwargs):
        calls.append(command)
        if command[0] == "python":
            processed = Path(command[command.index("--output-path") + 1])
            processed.write_bytes(b"silent-video")
        else:
            Path(command[-1]).write_bytes(b"video-with-audio")
        return type("ProcessResult", (), {"returncode": 0, "stderr": "", "stdout": ""})()

    monkeypatch.setattr(main.subprocess, "run", fake_run)
    output = tmp_path / "result.mp4"
    result = engine.swap_video(
        b"source-image",
        b"target-video",
        str(output),
        reference_frame_number=27,
        reference_face_position=1,
    )
    assert result == output
    assert output.read_bytes() == b"video-with-audio"
    command = calls[0]
    assert command[command.index("--face-selector-mode") + 1] == "reference"
    assert command[command.index("--face-selector-order") + 1] == "large-small"
    assert command[command.index("--reference-frame-number") + 1] == "27"
    assert command[command.index("--reference-face-position") + 1] == "1"
    assert calls[1][0] == "ffmpeg"
    assert "-map" in calls[1] and "1:a:0?" in calls[1]


def test_inspect_video_accepts_mov_container(monkeypatch):
    monkeypatch.setattr(
        main.subprocess,
        "run",
        lambda *_args, **_kwargs: type(
            "ProbeResult", (), {"stdout": "duration=12.0\nformat_name=mov", "returncode": 0}
        )(),
    )
    assert main.inspect_video(b"video") == 12.0


def test_video_face_detection_accepts_quicktime_mov(monkeypatch):
    monkeypatch.delenv("WORKERS_JSON", raising=False)
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.setattr(main, "inspect_video", lambda _data: 2.0)
    monkeypatch.setattr(
        main.face_swap_engine,
        "detect_video_faces",
        lambda _data: {
            "reference_frame_number": 0,
            "reference_time_seconds": 0.0,
            "faces": [{"image": "ZmFrZQ==", "score": 0.9}],
        },
    )
    response = client.post(
        "/api/video-faces",
        files={"target_video": ("clip.mov", b"mov-data", "video/quicktime")},
    )
    assert response.status_code == 200
    assert response.json()["faces"][0]["score"] == 0.9


@pytest.mark.parametrize(
    "path,files,data",
    [
        ("/api/enhance", {"image": ("input.png", make_png(), "image/png")}, None),
        (
            "/api/faceswap",
            {
                "source": ("source.png", make_png(), "image/png"),
                "target": ("target.png", make_png(), "image/png"),
            },
            None,
        ),
        (
            "/api/video-faces",
            {"target_video": ("clip.mp4", b"video", "video/mp4")},
            None,
        ),
        (
            "/api/faceswap-video",
            {
                "source": ("face.png", make_png(), "image/png"),
                "target_video": ("clip.mp4", b"video", "video/mp4"),
            },
            {"reference_frame_number": "0", "reference_face_position": "0"},
        ),
    ],
)
def test_processing_endpoints_require_configured_api_key(monkeypatch, path, files, data):
    monkeypatch.setenv("API_KEY", "endpoint-test-secret")
    response = client.post(path, files=files, data=data)
    assert response.status_code == 401
    assert "مفتاح الوصول" in response.json()["detail"]


def test_processing_endpoint_accepts_configured_api_key_for_enhancement(monkeypatch):
    monkeypatch.setenv("API_KEY", "endpoint-test-secret")
    response = client.post(
        "/api/enhance",
        files={"image": ("input.png", make_png(), "image/png")},
        headers={"Authorization": "Bearer endpoint-test-secret"},
    )
    assert response.status_code == 200


def test_health_reports_worker_pool_configuration(monkeypatch):
    monkeypatch.setenv("WORKERS_JSON", '[{"name":"worker-a","url":"https://worker.example"}]')
    monkeypatch.setattr(main.face_swap_engine, "is_available", lambda: True)
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["worker_pool_configured"] is True
    assert payload["engine_available"] is True


def test_video_swap_returns_controlled_unavailable_without_engine(monkeypatch):
    monkeypatch.delenv("WORKERS_JSON", raising=False)
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.setattr(main, "inspect_video", lambda _data: 2.0)
    monkeypatch.setattr(main.face_swap_engine, "is_available", lambda: False)
    response = client.post(
        "/api/faceswap-video",
        files={
            "source": ("face.png", make_png(), "image/png"),
            "target_video": ("clip.mp4", b"valid-video", "video/mp4"),
        },
    )
    assert response.status_code == 503
    assert "FaceFusion" in response.json()["detail"]


def test_enhance_corrects_exif_orientation_before_processing():
    buffer = BytesIO()
    image = Image.new("RGB", (20, 10), (20, 40, 60))
    exif = Image.Exif()
    exif[274] = 6
    image.save(buffer, format="JPEG", exif=exif)
    response = client.post(
        "/api/enhance",
        files={"image": ("rotated.jpg", buffer.getvalue(), "image/jpeg")},
    )
    assert response.status_code == 200
    result = Image.open(BytesIO(response.content))
    assert result.size == (20, 40)


def test_change_voice_rejects_unknown_voice_type():
    response = client.post(
        "/api/change-voice",
        data={"voice_type": "alien"},
        files={"audio": ("voice.wav", b"not-audio", "audio/wav")},
    )
    assert response.status_code == 400
    assert "نوع الصوت" in response.json()["detail"]


def test_change_voice_rejects_empty_audio():
    response = client.post(
        "/api/change-voice",
        data={"voice_type": "امرأة"},
        files={"audio": ("voice.wav", b"", "audio/wav")},
    )
    assert response.status_code == 400
    assert "فارغ" in response.json()["detail"]


def test_change_voice_requires_api_key(monkeypatch):
    monkeypatch.setenv("API_KEY", "audio-test-secret")
    response = client.post(
        "/api/change-voice",
        data={"voice_type": "رجل"},
        files={"audio": ("voice.wav", b"audio", "audio/wav")},
    )
    assert response.status_code == 401


def test_change_voice_returns_mp3_when_ffmpeg_succeeds(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(main, "inspect_audio", lambda _data: 2.0)

    def fake_run(command, **_kwargs):
        Path(command[-1]).write_bytes(b"mock-mp3-output")
        return SimpleNamespace(returncode=0, stderr="", stdout="")

    monkeypatch.setattr(main.subprocess, "run", fake_run)
    response = client.post(
        "/api/change-voice",
        data={"voice_type": "امرأة"},
        files={"audio": ("voice.wav", b"valid-audio-bytes", "audio/wav")},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("audio/mpeg")
    assert response.content == b"mock-mp3-output"


def test_enhance_uses_edsr_when_available(monkeypatch):
    monkeypatch.setattr(main, "ai_enhance_available", lambda: True)
    monkeypatch.setattr(main, "ai_enhance", lambda _data: make_png())
    response = client.post(
        "/api/enhance",
        files={"image": ("input.png", make_png(), "image/png")},
    )
    assert response.status_code == 200
    assert response.headers["x-enhancement-engine"] == "EDSR-x2"
    assert Image.open(BytesIO(response.content)).size == (32, 24)


def test_enhance_falls_back_when_edsr_fails(monkeypatch):
    monkeypatch.setattr(main, "ai_enhance_available", lambda: True)
    def fail(_data):
        raise RuntimeError("model unavailable")
    monkeypatch.setattr(main, "ai_enhance", fail)
    response = client.post(
        "/api/enhance",
        files={"image": ("input.png", make_png(), "image/png")},
    )
    assert response.status_code == 200
    assert response.headers["x-enhancement-engine"] == "Pillow-fallback"
    assert Image.open(BytesIO(response.content)).size == (64, 48)


def test_change_voice_rejects_unknown_eq_preset():
    response = client.post(
        "/api/change-voice",
        data={"voice_type": "رجل", "accent": "لهجة غير موجودة"},
        files={"audio": ("voice.wav", b"not-audio", "audio/wav")},
    )
    assert response.status_code == 400
    assert "طابع المعالجة" in response.json()["detail"]


def test_change_voice_passes_selected_eq_preset_to_ffmpeg(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(main, "inspect_audio", lambda _data: 2.0)
    captured = {}
    def fake_run(command, **_kwargs):
        captured["filter"] = command[command.index("-af") + 1]
        Path(command[-1]).write_bytes(b"mock-mp3-output")
        return SimpleNamespace(returncode=0, stderr="", stdout="")
    monkeypatch.setattr(main.subprocess, "run", fake_run)
    response = client.post(
        "/api/change-voice",
        data={"voice_type": "امرأة", "accent": "مصري"},
        files={"audio": ("voice.wav", b"valid-audio-bytes", "audio/wav")},
    )
    assert response.status_code == 200
    assert "equalizer=f=180" in captured["filter"]
    assert "equalizer=f=2500" in captured["filter"]


def test_audio_engine_status_does_not_claim_unconfigured_engines_are_online(monkeypatch):
    monkeypatch.delenv("CHATTERBOX_URL", raising=False)
    monkeypatch.delenv("ACESTEP_URL", raising=False)
    response = client.get("/api/audio-engines/status")
    assert response.status_code == 200
    empty_status = {"configured": False, "online": False, "static_online": False,
                    "dynamic_workers_available": False,
                    "dynamic_workers_online": 0,
                    "dynamic_workers_registered": 0}
    assert response.json() == {
        "voice_clone": empty_status,
        "music_generation": empty_status,
    }



def test_audio_engine_status_probes_configured_workers_without_leaking_secrets(monkeypatch):
    import audio_engines

    class FakeResponse:
        is_success = True
        def __init__(self, payload): self._payload = payload
        def json(self): return self._payload

    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self, *_args): return False
        async def get(self, url, **kwargs):
            if url == "https://voice.example/health":
                assert kwargs["headers"]["Authorization"] == "Bearer voice-secret"
                return FakeResponse({"status": "online", "engine": "Chatterbox-Multilingual", "model_loaded": True, "device": "cuda"})
            if url == "https://music.example/health":
                assert kwargs["headers"]["Authorization"] == "Bearer music-secret"
                return FakeResponse({"status": "offline"})
            raise AssertionError(url)

    monkeypatch.setenv("CHATTERBOX_URL", "https://voice.example")
    monkeypatch.setenv("CHATTERBOX_API_KEY", "voice-secret")
    monkeypatch.setenv("ACESTEP_URL", "https://music.example")
    monkeypatch.setenv("ACESTEP_API_KEY", "music-secret")
    monkeypatch.setattr(audio_engines.httpx, "AsyncClient", lambda **_kwargs: FakeClient())
    response = client.get("/api/audio-engines/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["voice_clone"]["configured"] is True
    assert payload["voice_clone"]["online"] is True
    assert payload["voice_clone"]["model_loaded"] is True
    assert payload["voice_clone"]["device"] == "cuda"
    assert payload["music_generation"]["configured"] is True
    assert payload["music_generation"]["online"] is False
    assert payload["music_generation"]["engine"] is None
    assert "voice-secret" not in response.text
    assert "music-secret" not in response.text


def test_voice_clone_requires_configured_chatterbox_worker(monkeypatch):
    monkeypatch.delenv("CHATTERBOX_URL", raising=False)
    response = client.post(
        "/api/voice-clone",
        data={"text": "اختبار صوت", "language": "ar", "voice_type": "رجل", "consent_confirmed": "true"},
        files={"reference_audio": ("sample.wav", b"fake-audio", "audio/wav")},
    )
    assert response.status_code == 503


def test_song_generation_requires_configured_ace_step_worker(monkeypatch):
    monkeypatch.delenv("ACESTEP_URL", raising=False)
    response = client.post(
        "/api/generate-song",
        data={
            "prompt": "أغنية مصرية حزينة",
            "lyrics": "كلمات تجريبية",
            "genre": "شعبي",
            "mood": "شجن",
            "language": "مصري",
            "voice_type": "رجل",
            "duration": 90,
        },
    )
    assert response.status_code == 503



def test_voice_clone_forwards_sample_to_chatterbox_and_returns_audio(monkeypatch):
    import audio_engines

    class FakeResponse:
        status_code = 200
        content = b"RIFF-test-wav"
        headers = {"content-type": "audio/wav"}
        text = ""

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def post(self, url, **kwargs):
            assert url == "https://voice.example/generate"
            assert kwargs["headers"]["Authorization"] == "Bearer voice-secret"
            assert kwargs["data"]["language_id"] == "ar"
            assert "reference_audio" in kwargs["files"]
            return FakeResponse()

    monkeypatch.setenv("CHATTERBOX_URL", "https://voice.example")
    monkeypatch.setenv("CHATTERBOX_API_KEY", "voice-secret")
    monkeypatch.setattr(audio_engines.httpx, "AsyncClient", lambda **_kwargs: FakeClient())
    response = client.post(
        "/api/voice-clone",
        data={"text": "اختبار", "language": "ar", "voice_type": "رجل", "consent_confirmed": "true"},
        files={"reference_audio": ("sample.wav", b"audio-bytes", "audio/wav")},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("audio/wav")
    assert response.content == b"RIFF-test-wav"


def test_song_generation_submits_polls_and_downloads_mp3(monkeypatch):
    import audio_engines

    class FakeResponse:
        def __init__(self, status_code=200, payload=None, content=b"", headers=None):
            self.status_code = status_code
            self._payload = payload or {}
            self.content = content
            self.headers = headers or {}
            self.text = ""

        def json(self):
            return self._payload

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError("unexpected HTTP failure")

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def post(self, url, **kwargs):
            if url.endswith("/release_task"):
                assert kwargs["json"]["vocal_language"] == "ar"
                return FakeResponse(payload={"data": {"task_id": "task-123"}})
            assert url.endswith("/query_result")
            return FakeResponse(payload={"data": [{
                "task_id": "task-123",
                "status": 1,
                "result": '[{"file":"/v1/audio?path=/tmp/song.mp3"}]',
            }]})

        async def get(self, url, **kwargs):
            assert url == "https://music.example/v1/audio?path=/tmp/song.mp3"
            return FakeResponse(content=b"ID3-test-mp3", headers={"content-type": "audio/mpeg"})

    async def no_sleep(_seconds):
        return None

    monkeypatch.setenv("ACESTEP_URL", "https://music.example")
    monkeypatch.setenv("ACESTEP_API_KEY", "music-secret")
    monkeypatch.setattr(audio_engines.httpx, "AsyncClient", lambda **_kwargs: FakeClient())
    monkeypatch.setattr(audio_engines.asyncio, "sleep", no_sleep)
    response = client.post(
        "/api/generate-song",
        data={
            "prompt": "أغنية مصرية",
            "lyrics": "كلمات تجريبية",
            "genre": "شعبي",
            "mood": "شجن",
            "language": "مصري",
            "voice_type": "رجل",
            "instrumental": "false",
            "duration": "90",
        },
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("audio/mpeg")
    assert response.content == b"ID3-test-mp3"


def test_dynamic_worker_registration_and_heartbeat_api(monkeypatch, tmp_path):
    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "api-registry.sqlite3"))
    monkeypatch.setenv("WORKER_REGISTRATION_TOKEN", "api-registration-secret")
    payload = {
        "name": "api-worker-1",
        "url": "https://api-worker.example",
        "daily_jobs": 5,
        "capabilities": ["faceswap-image", "enhance"],
    }
    denied = client.post("/pool/register", json=payload,
                         headers={"X-Worker-Registration-Token": "wrong"})
    assert denied.status_code == 401

    registered = client.post("/pool/register", json=payload,
                              headers={"X-Worker-Registration-Token": "api-registration-secret"})
    assert registered.status_code == 200
    assert registered.json()["registered"] is True

    heartbeat = client.post(
        "/pool/workers/api-worker-1/heartbeat",
        headers={"X-Worker-Registration-Token": "api-registration-secret"},
    )
    assert heartbeat.status_code == 200
    assert heartbeat.json()["heartbeat"] == "accepted"

    monkeypatch.delenv("API_KEY", raising=False)
    status = client.get("/pool/registry")
    assert status.status_code == 200
    assert status.json()["registered"] == 1
    assert status.json()["online"] == 1


def test_manager_capabilities_reports_only_healthy_quota_ready_workers(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)

    async def fake_pool_status():
        return {
            "configured": 3,
            "workers": [
                {"name": "face-1", "online": True, "accepting_new_jobs": True,
                 "capabilities": ["faceswap-image", "enhance"]},
                {"name": "voice-1", "online": True, "accepting_new_jobs": True,
                 "capabilities": ["voice"]},
                {"name": "offline-song", "online": False, "accepting_new_jobs": False,
                 "capabilities": ["songs"]},
            ],
        }

    async def fake_audio_status():
        return {
            "voice_clone": {"static_online": False, "online": True},
            "music_generation": {"static_online": False, "online": False},
        }

    import audio_engines
    monkeypatch.setattr(main, "pool_status", fake_pool_status)
    monkeypatch.setattr(audio_engines, "audio_engines_status", fake_audio_status)
    response = client.get("/api/capabilities")
    assert response.status_code == 200
    payload = response.json()
    assert payload["manager"] == "online"
    assert payload["online_workers"] == 2
    assert payload["ready_workers"] == 2
    assert payload["workers_by_capability"]["faceswap-image"] == 1
    assert payload["workers_by_capability"]["voice"] == 1
    assert payload["workers_by_capability"]["songs"] == 0
    assert payload["tools"]["voice_clone"] is True
    assert payload["tools"]["music_generation"] is False
    assert "url" not in response.text
    assert "api_key" not in response.text


def test_manager_capabilities_requires_api_key_when_configured(monkeypatch):
    monkeypatch.setenv("API_KEY", "manager-secret")
    response = client.get("/api/capabilities")
    assert response.status_code == 401


def test_dynamic_worker_registration_rejects_http_and_invalid_capability(monkeypatch, tmp_path):
    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "api-invalid-registry.sqlite3"))
    monkeypatch.setenv("WORKER_REGISTRATION_TOKEN", "api-registration-secret")
    headers = {"X-Worker-Registration-Token": "api-registration-secret"}
    insecure = client.post("/pool/register", json={
        "name": "insecure-worker", "url": "http://worker.example",
        "daily_jobs": 5, "capabilities": ["faceswap-image"],
    }, headers=headers)
    assert insecure.status_code == 400
    unsupported = client.post("/pool/register", json={
        "name": "unsupported-worker", "url": "https://worker.example",
        "daily_jobs": 5, "capabilities": ["unknown-engine"],
    }, headers=headers)
    assert unsupported.status_code == 400


def test_audio_engine_status_reports_dynamic_worker_capabilities(monkeypatch, tmp_path):
    import worker_registry
    monkeypatch.setenv("POOL_DB_PATH", str(tmp_path / "dynamic-audio-status.sqlite3"))
    monkeypatch.delenv("CHATTERBOX_URL", raising=False)
    monkeypatch.delenv("ACESTEP_URL", raising=False)
    monkeypatch.setattr(
        worker_registry, "registered_workers",
        lambda capability=None: [{"name": "voice-1"}] if capability == "voice" else (
            [{"name": "songs-1"}] if capability == "songs" else []
        ),
    )
    response = client.get("/api/audio-engines/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["voice_clone"]["dynamic_workers_available"] is True
    assert payload["music_generation"]["dynamic_workers_available"] is True
    assert payload["voice_clone"]["online"] is False
    assert payload["music_generation"]["online"] is False


def test_voice_clone_api_uses_dynamic_worker_dispatch(monkeypatch):
    import audio_engines
    async def fake_dispatch(*_args):
        return b"dynamic-voice-bytes", "voice-worker-1", "audio/wav"
    monkeypatch.setattr(audio_engines, "has_workers", lambda capability: capability == "voice")
    monkeypatch.setattr(audio_engines, "dispatch_chatterbox", fake_dispatch)
    response = client.post(
        "/api/voice-clone",
        data={"text": "اختبار", "language": "ar", "voice_type": "رجل", "consent_confirmed": "true"},
        files={"reference_audio": ("sample.wav", b"reference", "audio/wav")},
    )
    assert response.status_code == 200
    assert response.content == b"dynamic-voice-bytes"
    assert response.headers["x-worker-name"] == "voice-worker-1"


def test_song_generation_api_uses_dynamic_worker_dispatch(monkeypatch):
    import audio_engines
    async def fake_dispatch(_payload):
        return b"dynamic-mp3-bytes", "song-worker-1"
    monkeypatch.setattr(audio_engines, "has_workers", lambda capability: capability == "songs")
    monkeypatch.setattr(audio_engines, "dispatch_ace_step", fake_dispatch)
    response = client.post(
        "/api/generate-song",
        data={
            "prompt": "أغنية مصرية حزينة", "lyrics": "كلمات", "genre": "شعبي",
            "mood": "شجن", "language": "مصري", "voice_type": "رجل", "duration": "90",
        },
    )
    assert response.status_code == 200
    assert response.content == b"dynamic-mp3-bytes"
    assert response.headers["x-worker-name"] == "song-worker-1"


def test_static_song_generation_rejects_cross_origin_audio_download(monkeypatch):
    import audio_engines

    class FakeResponse:
        def __init__(self, payload=None, content=b"", headers=None):
            self.status_code = 200
            self._payload = payload or {}
            self.content = content
            self.headers = headers or {}
            self.text = ""
        def json(self): return self._payload
        def raise_for_status(self): return None

    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self, *_args): return False
        async def post(self, url, **kwargs):
            if url.endswith("/release_task"):
                return FakeResponse(payload={"data": {"task_id": "unsafe-task"}})
            return FakeResponse(payload={"data": [{
                "status": 1, "result": '[{"file":"https://evil.example/steal.mp3"}]'
            }]})
        async def get(self, url, **kwargs):
            raise AssertionError("cross-origin URL must be rejected before download")

    monkeypatch.setattr(audio_engines, "has_workers", lambda _capability: False)
    monkeypatch.setenv("ACESTEP_URL", "https://music.example")
    monkeypatch.setattr(audio_engines.httpx, "AsyncClient", lambda **_kwargs: FakeClient())
    async def no_sleep(_seconds): return None
    monkeypatch.setattr(audio_engines.asyncio, "sleep", no_sleep)
    response = client.post(
        "/api/generate-song",
        data={"prompt": "test song", "lyrics": "test", "duration": "30"},
    )
    assert response.status_code == 502
    assert "غير آمن" in response.json()["detail"]


def test_audio_url_rejects_malformed_port():
    import pytest
    from fastapi import HTTPException
    from audio_engines import _resolve_audio_url

    with pytest.raises(HTTPException) as error:
        _resolve_audio_url("https://music.example", "https://music.example:invalid/song.mp3")
    assert error.value.status_code == 502


def test_shorts_render_api_returns_mp4_and_forwards_optional_assets(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    captured = {}

    def fake_render(images, audio, subtitles, aspect, seconds_per_image):
        captured.update(
            images=images, audio=audio, subtitles=subtitles,
            aspect=aspect, seconds_per_image=seconds_per_image,
        )
        return b"fake-mp4-content"

    monkeypatch.setattr(main, "render_slideshow", fake_render)
    response = client.post(
        "/api/shorts/render",
        data={"aspect": "16:9", "seconds_per_image": "2.5"},
        files=[
            ("images", ("one.png", make_png(), "image/png")),
            ("images", ("two.png", make_png(), "image/png")),
            ("audio", ("voice.mp3", b"audio-data", "audio/mpeg")),
            ("subtitles", ("captions.srt", b"1\n00:00:00,000 --> 00:00:02,000\nHello\n", "application/x-subrip")),
        ],
    )

    assert response.status_code == 200
    assert response.content == b"fake-mp4-content"
    assert response.headers["content-type"].startswith("video/mp4")
    assert captured["images"] == [make_png(), make_png()]
    assert captured["audio"] == b"audio-data"
    assert captured["subtitles"].startswith(b"1\n")
    assert captured["aspect"] == "16:9"
    assert captured["seconds_per_image"] == 2.5


def test_shorts_render_api_requires_api_key_when_configured(monkeypatch):
    monkeypatch.setenv("API_KEY", "shorts-secret")
    response = client.post(
        "/api/shorts/render",
        files=[("images", ("one.png", make_png(), "image/png"))],
    )
    assert response.status_code == 401
    assert "مفتاح الوصول" in response.json()["detail"]


def test_shorts_render_api_rejects_more_than_thirty_images(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    files = [
        ("images", (f"image-{index}.png", make_png(), "image/png"))
        for index in range(31)
    ]
    response = client.post("/api/shorts/render", files=files)
    assert response.status_code == 400


def test_shorts_render_api_rejects_empty_image_upload(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    response = client.post(
        "/api/shorts/render",
        files=[("images", ("empty.png", b"", "image/png"))],
    )
    assert response.status_code == 400
    assert "فارغة" in response.json()["detail"]


def test_shorts_render_api_rejects_unsupported_aspect(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    response = client.post(
        "/api/shorts/render",
        data={"aspect": "4:3"},
        files=[("images", ("one.png", make_png(), "image/png"))],
    )
    assert response.status_code == 400
    assert "نسبة العرض" in response.json()["detail"]


def test_shorts_render_api_rejects_invalid_image_duration(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    response = client.post(
        "/api/shorts/render",
        data={"seconds_per_image": "0.5"},
        files=[("images", ("one.png", make_png(), "image/png"))],
    )
    assert response.status_code == 400
    assert "مدة كل صورة" in response.json()["detail"]


def test_shorts_render_api_rejects_non_utf8_subtitles(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.setattr(main, "render_slideshow", lambda *_args: pytest.fail("invalid subtitles must be rejected before FFmpeg"))
    response = client.post(
        "/api/shorts/render",
        files=[
            ("images", ("one.png", make_png(), "image/png")),
            ("subtitles", ("captions.srt", b"\xff\xfe", "application/x-subrip")),
        ],
    )
    assert response.status_code == 400
    assert "UTF-8" in response.json()["detail"]


def test_manager_capabilities_reports_local_voice_effects_without_clone_worker(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)

    async def empty_pool():
        return {"configured": 0, "workers": []}

    async def no_audio_engines():
        return {
            "voice_clone": {"static_online": False, "online": False},
            "music_generation": {"static_online": False, "online": False},
        }

    import audio_engines
    monkeypatch.setattr(main, "pool_status", empty_pool)
    monkeypatch.setattr(audio_engines, "audio_engines_status", no_audio_engines)
    monkeypatch.setattr(main.shutil, "which", lambda executable: (
        "/usr/bin/ffmpeg" if executable == "ffmpeg" else None
    ))
    response = client.get("/api/capabilities")
    assert response.status_code == 200
    tools = response.json()["tools"]
    assert tools["voice_effects"] is True
    assert tools["voice_clone"] is False
    assert tools["music_generation"] is False



def test_capabilities_distinguish_voice_effects_from_voice_clone(monkeypatch):
    async def empty_pool():
        return {"configured": 0, "workers": []}

    async def no_audio_engines():
        return {
            "voice_clone": {"static_online": False, "online": False},
            "music_generation": {"static_online": False, "online": False},
        }

    import audio_engines
    monkeypatch.setattr(main, "pool_status", empty_pool)
    monkeypatch.setattr(audio_engines, "audio_engines_status", no_audio_engines)
    monkeypatch.setattr(
        main.shutil, "which",
        lambda name: "/usr/bin/ffmpeg" if name == "ffmpeg" else None,
    )
    monkeypatch.setattr(main.face_swap_engine, "is_available", lambda: False)
    monkeypatch.setattr(main, "ai_enhance_available", lambda: False)

    response = client.get("/api/capabilities")

    assert response.status_code == 200
    tools = response.json()["tools"]
    assert tools["voice_effects"] is True
    assert tools["voice_clone"] is False
    assert tools["music_generation"] is False


def test_voice_clone_rejects_missing_consent_before_worker_dispatch(monkeypatch):
    import audio_engines
    called = False

    async def unexpected_dispatch(*_args, **_kwargs):
        nonlocal called
        called = True
        return b"audio", "voice-worker", "audio/wav"

    monkeypatch.setattr(audio_engines, "has_workers", lambda _capability=None: True)
    monkeypatch.setattr(audio_engines, "dispatch_chatterbox", unexpected_dispatch)
    response = client.post(
        "/api/voice-clone",
        data={"text": "مرحبا", "language": "ar"},
        files={"reference_audio": ("reference.wav", b"reference-audio", "audio/wav")},
    )
    assert response.status_code == 403
    assert called is False


def test_voice_clone_forwards_request_only_after_explicit_consent(monkeypatch):
    import audio_engines
    async def fake_dispatch(audio, filename, media_type, data):
        assert audio == b"reference-audio"
        assert filename == "reference.wav"
        assert media_type == "audio/wav"
        assert data == {"text": "مرحبا", "language_id": "ar"}
        return b"generated-audio", "voice-worker", "audio/wav"

    monkeypatch.setattr(audio_engines, "has_workers", lambda _capability=None: True)
    monkeypatch.setattr(audio_engines, "dispatch_chatterbox", fake_dispatch)
    response = client.post(
        "/api/voice-clone",
        data={"text": "مرحبا", "language": "ar", "consent_confirmed": "true"},
        files={"reference_audio": ("reference.wav", b"reference-audio", "audio/wav")},
    )
    assert response.status_code == 200
    assert response.content == b"generated-audio"
    assert response.headers["x-worker-name"] == "voice-worker"
