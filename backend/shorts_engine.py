"""Free FFmpeg-based short-video assembly from user-provided assets.

This is a deterministic editor/renderer, not a text-to-video or identity-generation model.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from typing import Sequence

from PIL import Image
from io import BytesIO


MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_IMAGE_PIXELS = 25_000_000
MAX_AUDIO_BYTES = 50 * 1024 * 1024
MAX_SUBTITLE_BYTES = 1 * 1024 * 1024
MAX_IMAGES = 30
MAX_TOTAL_SECONDS = 90


def _escape_subtitle_path(path: Path) -> str:
    # FFmpeg filter option escaping (POSIX temporary paths).
    value = str(path.resolve()).replace("\\", "\\\\").replace(":", "\\:")
    return value.replace("'", "\\'")


def render_slideshow(
    images: Sequence[bytes],
    audio: bytes | None = None,
    subtitles: bytes | None = None,
    aspect: str = "9:16",
    seconds_per_image: float = 3.0,
) -> bytes:
    if not images or len(images) > MAX_IMAGES:
        raise ValueError(f"اختر من صورة واحدة إلى {MAX_IMAGES} صور.")
    if aspect not in {"9:16", "16:9", "1:1"}:
        raise ValueError("نسبة العرض غير مدعومة.")
    if not 1.0 <= seconds_per_image <= 8.0:
        raise ValueError("مدة كل صورة يجب أن تكون بين ثانية و8 ثوانٍ.")
    if audio is not None and len(audio) > MAX_AUDIO_BYTES:
        raise ValueError("ملف الصوت أكبر من 50 ميجابايت.")
    if subtitles is not None and len(subtitles) > MAX_SUBTITLE_BYTES:
        raise ValueError("ملف الترجمة أكبر من 1 ميجابايت.")
    for data in images:
        if not data or len(data) > MAX_IMAGE_BYTES:
            raise ValueError("إحدى الصور فارغة أو أكبر من 15 ميجابايت.")
        try:
            with Image.open(BytesIO(data)) as im:
                if im.width < 1 or im.height < 1 or im.width * im.height > MAX_IMAGE_PIXELS:
                    raise ValueError("أبعاد إحدى الصور أكبر من الحد المسموح.")
                im.verify()
        except Exception as exc:
            raise ValueError("أحد الملفات المرفوعة ليس صورة صالحة.") from exc

    total = len(images) * seconds_per_image
    if total > MAX_TOTAL_SECONDS:
        raise ValueError(f"المدة الإجمالية تتجاوز {MAX_TOTAL_SECONDS} ثانية.")

    dimensions = {"9:16": (720, 1280), "16:9": (1280, 720), "1:1": (1080, 1080)}
    width, height = dimensions[aspect]
    if not shutil_which("ffmpeg"):
        raise RuntimeError("FFmpeg غير مثبت على خادم المعالجة.")

    with tempfile.TemporaryDirectory(prefix="ai_shorts_") as folder:
        root = Path(folder)
        input_paths: list[Path] = []
        for index, data in enumerate(images):
            path = root / f"image_{index:02d}.png"
            with Image.open(BytesIO(data)) as opened:
                opened.convert("RGB").save(path, format="PNG")
            input_paths.append(path)

        audio_path = None
        if audio:
            audio_path = root / "voice_audio"
            audio_path.write_bytes(audio)

        subtitle_path = None
        if subtitles:
            subtitle_path = root / "captions.srt"
            subtitle_path.write_bytes(subtitles.decode("utf-8-sig").encode("utf-8"))

        output_path = root / "short.mp4"
        command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
        for path in input_paths:
            command += ["-loop", "1", "-framerate", "25", "-t", str(seconds_per_image), "-i", str(path)]
        if audio_path:
            command += ["-i", str(audio_path)]

        filters = []
        labels = []
        for index in range(len(input_paths)):
            label = f"v{index}"
            filters.append(
                f"[{index}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},setsar=1,fps=25,format=yuv420p[{label}]"
            )
            labels.append(f"[{label}]")
        filters.append(f"{''.join(labels)}concat=n={len(images)}:v=1:a=0[vout]")
        video_label = "[vout]"
        if subtitle_path:
            filters.append(f"[vout]subtitles='{_escape_subtitle_path(subtitle_path)}'[vsub]")
            video_label = "[vsub]"
        command += ["-filter_complex", ";".join(filters), "-map", video_label]
        if audio_path:
            command += ["-map", f"{len(images)}:a:0", "-t", str(total), "-c:a", "aac", "-b:a", "160k"]
        command += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", "-t", str(total), str(output_path)]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=240, check=False)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("انتهى وقت تركيب الفيديو قبل اكتماله.") from exc
        if result.returncode != 0 or not output_path.exists() or output_path.stat().st_size == 0:
            detail = (result.stderr or "FFmpeg failed")[-1200:]
            raise RuntimeError(f"فشل تركيب الفيديو: {detail}")
        return output_path.read_bytes()


def shutil_which(binary: str) -> str | None:
    # Kept local to avoid another dependency.
    import shutil
    return shutil.which(binary)
