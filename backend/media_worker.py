"""CPU-only FFmpeg worker for General AI voice effects and Shorts rendering."""
import asyncio
import io
import os
import secrets
import subprocess
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import Response

from shorts_engine import render_slideshow

app = FastAPI(title="General AI FFmpeg Media Worker")
MAX_AUDIO_BYTES = 30 * 1024 * 1024


def verify_key(authorization: str | None):
    expected = os.getenv("WORKER_API_KEY", "").strip()
    if expected and not secrets.compare_digest(authorization or "", f"Bearer {expected}"):
        raise HTTPException(401, "Invalid worker API key")


@app.get("/health")
async def health():
    ffmpeg = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, timeout=5)
    return {"status": "online" if ffmpeg.returncode == 0 else "offline",
            "engine": "FFmpeg-Media-Worker", "voice_effects": True, "shorts_render": True}


def inspect_audio(data: bytes) -> None:
    with tempfile.NamedTemporaryFile(suffix=".audio") as temp:
        temp.write(data)
        temp.flush()
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a:0",
             "-show_entries", "stream=codec_type:format=duration",
             "-of", "default=noprint_wrappers=1", temp.name],
            capture_output=True, text=True, timeout=20, check=True,
        )
        values = dict(line.split("=", 1) for line in probe.stdout.splitlines() if "=" in line)
        duration = float(values.get("duration", "0"))
        if values.get("codec_type") != "audio" or not 0 < duration <= 600:
            raise ValueError("Invalid audio stream or duration")


@app.post("/api/change-voice")
async def change_voice(
    audio: UploadFile = File(...),
    voice_type: str = Form(...),
    accent: str = Form(default="محايد"),
    authorization: str | None = Header(default=None),
):
    verify_key(authorization)
    if voice_type not in {"رجل", "امرأة", "طفل"}:
        raise HTTPException(400, "نوع الصوت غير مدعوم.")
    accent_filters = {
        "محايد": "anull",
        "مصري": "equalizer=f=180:t=q:w=1:g=1.5,equalizer=f=2500:t=q:w=1:g=1.0",
        "خليجي": "equalizer=f=300:t=q:w=1:g=1.0,equalizer=f=4500:t=q:w=1:g=1.2",
        "فصحى": "equalizer=f=220:t=q:w=1:g=0.8,equalizer=f=3200:t=q:w=1:g=1.4",
        "إنجليزي أمريكي": "equalizer=f=150:t=q:w=1:g=1.0,equalizer=f=2800:t=q:w=1:g=1.0",
        "إنجليزي بريطاني": "equalizer=f=180:t=q:w=1:g=0.8,equalizer=f=3600:t=q:w=1:g=1.0",
    }
    if accent not in accent_filters:
        raise HTTPException(400, "طابع المعالجة الصوتية غير مدعوم.")
    data = await audio.read(MAX_AUDIO_BYTES + 1)
    if not data:
        raise HTTPException(400, "ملف الصوت فارغ.")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "الحد الأقصى للصوت 30 ميجابايت.")
    try:
        await asyncio.to_thread(inspect_audio, data)
        pitch = {"رجل": 0.88, "امرأة": 1.12, "طفل": 1.24}[voice_type]
        with tempfile.TemporaryDirectory(prefix="general-ai-voice-") as folder:
            source = Path(folder) / "input.audio"
            output = Path(folder) / "changed-voice.mp3"
            source.write_bytes(data)
            rate = 48000
            chain = (f"asetrate={int(rate * pitch)},aresample={rate},"
                     f"atempo={1.0 / pitch:.6f},highpass=f=80,lowpass=f=12000,{accent_filters[accent]}")
            result = await asyncio.to_thread(
                subprocess.run,
                ["ffmpeg", "-y", "-v", "error", "-i", str(source), "-vn",
                 "-af", chain, "-codec:a", "libmp3lame", "-b:a", "192k", str(output)],
                capture_output=True, text=True, timeout=300, check=False,
            )
            if result.returncode or not output.is_file() or output.stat().st_size == 0:
                raise RuntimeError((result.stderr or "FFmpeg failed")[-1200:])
            return Response(output.read_bytes(), media_type="audio/mpeg",
                            headers={"Content-Disposition": 'attachment; filename="changed-voice.mp3"'})
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(400, "تعذر تحويل ملف الصوت.") from exc


@app.post("/api/shorts/render")
async def shorts_render(
    images: list[UploadFile] = File(...),
    audio: UploadFile | None = File(default=None),
    subtitles: UploadFile | None = File(default=None),
    aspect: str = Form(default="9:16"),
    seconds_per_image: float = Form(default=3.0),
    authorization: str | None = Header(default=None),
):
    verify_key(authorization)
    if not images or len(images) > 30:
        raise HTTPException(400, "ارفع من صورة واحدة إلى 30 صورة.")
    image_data = []
    for item in images:
        data = await item.read(15 * 1024 * 1024 + 1)
        if len(data) > 15 * 1024 * 1024:
            raise HTTPException(413, "الحد الأقصى لكل صورة 15 ميجابايت.")
        image_data.append(data)
    audio_data = await audio.read(50 * 1024 * 1024 + 1) if audio else None
    if audio_data and len(audio_data) > 50 * 1024 * 1024:
        raise HTTPException(413, "الحد الأقصى للصوت 50 ميجابايت.")
    subtitle_data = await subtitles.read(1024 * 1024 + 1) if subtitles else None
    if subtitle_data and len(subtitle_data) > 1024 * 1024:
        raise HTTPException(413, "ملف الترجمة أكبر من 1 ميجابايت.")
    if subtitle_data:
        try: subtitle_data.decode("utf-8-sig")
        except UnicodeDecodeError: raise HTTPException(400, "ملف SRT لازم يكون UTF-8.")
    try:
        video = await asyncio.to_thread(render_slideshow, image_data, audio_data, subtitle_data, aspect, seconds_per_image)
        return Response(video, media_type="video/mp4",
                        headers={"Content-Disposition": 'attachment; filename="ai-short.mp4"',
                                 "X-Video-Engine": "FFmpeg-Shorts-Assembler"})
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from None
