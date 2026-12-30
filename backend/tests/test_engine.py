from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import engine


def test_face_swap_builds_expected_facefusion_command(tmp_path, monkeypatch):
    script = tmp_path / "facefusion.py"
    script.write_text("# test stub", encoding="utf-8")
    output = tmp_path / "result.png"
    processor = engine.FaceSwapEngine()
    processor.facefusion_path = script
    processor.python_path = "python-test"
    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["kwargs"] = kwargs
        Path(command[command.index("--output-path") + 1]).write_bytes(b"png-result")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(engine.subprocess, "run", fake_run)
    result = processor.swap_faces(b"source-bytes", b"target-bytes", str(output))

    assert result == output
    assert output.read_bytes() == b"png-result"
    command = captured["command"]
    assert command[:3] == ["python-test", str(script), "headless-run"]
    assert "--source-paths" in command
    assert "--target-path" in command
    assert "--output-path" in command
    assert "--processors" in command
    assert command[command.index("--processors") + 1] == "face_swapper"
    assert captured["kwargs"]["timeout"] == 900
    assert captured["kwargs"]["check"] is False


def test_face_swap_surfaces_facefusion_error(tmp_path, monkeypatch):
    script = tmp_path / "facefusion.py"
    script.write_text("# test stub", encoding="utf-8")
    processor = engine.FaceSwapEngine()
    processor.facefusion_path = script

    monkeypatch.setattr(
        engine.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=1, stdout="", stderr="FaceFusion test failure"
        ),
    )

    try:
        processor.swap_faces(b"source", b"target", str(tmp_path / "result.png"))
        assert False, "Expected FaceFusion failure to be raised"
    except RuntimeError as error:
        assert "FaceFusion test failure" in str(error)


def test_swap_video_builds_expected_command_and_muxes_audio(tmp_path, monkeypatch):
    script = tmp_path / "facefusion.py"
    script.write_text("# test stub", encoding="utf-8")
    output = tmp_path / "result.mp4"
    processor = engine.FaceSwapEngine()
    processor.facefusion_path = script
    processor.python_path = "python-test"
    commands = []

    def fake_run(command, **kwargs):
        commands.append(command)
        out_idx = command.index("--output-path") + 1 if "--output-path" in command else None
        if out_idx:
            Path(command[out_idx]).write_bytes(b"video-bytes")
        elif "ffmpeg" in command:
            Path(command[-1]).write_bytes(b"muxed-video")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(engine.subprocess, "run", fake_run)
    result = processor.swap_video(b"source-bytes", b"target-bytes", str(output), reference_frame_number=5, reference_face_position=1)

    assert result == output
    assert output.read_bytes() == b"muxed-video"
    assert any("--face-selector-mode" in cmd and "reference" in cmd for cmd in commands)
    assert any("ffmpeg" in cmd for cmd in commands)


def test_detect_video_faces_returns_faces(tmp_path, monkeypatch):
    script = tmp_path / "facefusion.py"
    script.write_text("# test stub", encoding="utf-8")
    processor = engine.FaceSwapEngine()
    processor.facefusion_path = script
    processor.python_path = "python-test"

    import json
    detector_output = json.dumps({
        "reference_frame_number": 10,
        "reference_time_seconds": 0.4,
        "faces": [{"image": "base64data", "score": 0.95}]
    })

    monkeypatch.setattr(
        engine.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout=detector_output, stderr=""
        ),
    )

    result = processor.detect_video_faces(b"video-bytes")
    assert result["reference_frame_number"] == 10
    assert len(result["faces"]) == 1
    assert result["faces"][0]["score"] == 0.95


def test_detect_video_faces_raises_on_no_faces(tmp_path, monkeypatch):
    script = tmp_path / "facefusion.py"
    script.write_text("# test stub", encoding="utf-8")
    processor = engine.FaceSwapEngine()
    processor.facefusion_path = script
    processor.python_path = "python-test"

    import json
    detector_output = json.dumps({
        "reference_frame_number": 0,
        "reference_time_seconds": 0.0,
        "faces": []
    })

    monkeypatch.setattr(
        engine.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout=detector_output, stderr=""
        ),
    )

    try:
        processor.detect_video_faces(b"video-bytes")
        assert False, "Expected error when no faces found"
    except RuntimeError as error:
        assert "لم يتم العثور على وجوه واضحة في الفيديو." in str(error)


def test_swap_faces_raises_on_empty_images(tmp_path):
    script = tmp_path / "facefusion.py"
    script.write_text("# test stub", encoding="utf-8")
    processor = engine.FaceSwapEngine()
    processor.facefusion_path = script
    try:
        processor.swap_faces(b"", b"target", str(tmp_path / "out.png"))
        assert False, "Expected ValueError on empty source"
    except ValueError as e:
        assert "cannot be empty" in str(e)

    try:
        processor.swap_faces(b"source", b"", str(tmp_path / "out.png"))
        assert False, "Expected ValueError on empty target"
    except ValueError as e:
        assert "cannot be empty" in str(e)


def test_swap_video_raises_on_empty_inputs(tmp_path):
    script = tmp_path / "facefusion.py"
    script.write_text("# test stub", encoding="utf-8")
    processor = engine.FaceSwapEngine()
    processor.facefusion_path = script
    try:
        processor.swap_video(b"", b"target", str(tmp_path / "out.mp4"))
        assert False, "Expected ValueError on empty source"
    except ValueError as e:
        assert "cannot be empty" in str(e)

    try:
        processor.swap_video(b"source", b"", str(tmp_path / "out.mp4"))
        assert False, "Expected ValueError on empty target"
    except ValueError as e:
        assert "cannot be empty" in str(e)


def test_detect_video_faces_raises_on_empty_video(tmp_path):
    script = tmp_path / "facefusion.py"
    script.write_text("# test stub", encoding="utf-8")
    processor = engine.FaceSwapEngine()
    processor.facefusion_path = script
    try:
        processor.detect_video_faces(b"")
        assert False, "Expected ValueError on empty video"
    except ValueError as e:
        assert "cannot be empty" in str(e)


