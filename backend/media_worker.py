"""Persistent CPU-only FFmpeg worker with self-registration to General AI control plane."""
from __future__ import annotations

import asyncio
import logging
import os
import secrets
import shutil
import subprocess
import tempfile
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import httpx
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import Response

from shorts_engine import render_slideshow

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("general-ai.media-worker")

MANAGER_URL = os.getenv("MANAGER_URL", "https://general-ai-control-plane.esam1905.workers.dev").rstrip("/")
WORKER_NAME = os.getenv("WORKER_NAME", "general-ai-media-01")
PUBLIC_WORKER_URL = os.getenv("PUBLIC_WORKER_URL", "").rstrip("/")
REGISTRATION_TOKEN = os.getenv("WORKER_REGISTRATION_TOKEN", "")
WORKER_API_KEY = os.getenv("WORKER_API_KEY") or secrets.token_urlsafe(32)
DAILY_JOBS = max(1, min(10000, int(os.getenv("WORKER_DAILY_JOBS", "100"))))
CAPABILITIES = ["voice-effects", "shorts"]
MAX_AUDIO_BYTES = 30 * 1024 * 1024


def verify_key(authorization: str | None):
    if not secrets.compare_digest(authorization or "", f"Bearer {WORKER_API_KEY}"):
        raise HTTPException(401, "Worker authentication required")


async def _register(client: httpx.AsyncClient) -> bool:
    if not PUBLIC_WORKER_URL.startswith("https://") or not REGISTRATION_TOKEN:
        logger.warning("Auto-registration needs a stable HTTPS origin and manager registration secret")
        return False
    payload = {
        "name": WORKER_NAME,
        "url": PUBLIC_WORKER_URL,
        "api_key": WORKER_API_KEY,
        "capabilities": CAPABILITIES,
        "daily_jobs": DAILY_JOBS,
    }
    try:
        response = await client.post(
            f"{MANAGER_URL}/pool/register", json=payload,
            headers={"x-worker-registration-token": REGISTRATION_TOKEN}, timeout=15,
        )
        response.raise_for_status()
        logger.info("Worker registered with control plane: %s", WORKER_NAME)
        return True
    except Exception as exc:
        logger.warning("Worker registration retry: %s", type(exc).__name__)
        return False


async def _registration_loop():
    registered = False
    async with httpx.AsyncClient() as client:
        while True:
            if not registered:
                registered = await _register(client)
            else:
                try:
                    response = await client.post(
                        f"{MANAGER_URL}/pool/workers/{WORKER_NAME}/heartbeat",
                        headers={"x-worker-registration-token": REGISTRATION_TOKEN}, timeout=15,
                    )
                    if response.status_code == 404:
                        registered = False
                    else:
                        response.raise_for_status()
                except Exception as exc:
                    logger.warning("Worker heartbeat retry: %s", type(exc).__name__)
            await asyncio.sleep(45)


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(_registration_loop())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="General AI FFmpeg Media Worker", version="1.1.0", lifespan=lifespan)


@app.get("/health")
async def health():
    available = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
    return {
        "status": "online" if available else "offline",
        "engine": "FFmpeg-Media-Worker",
        "engine_available": available,
        "capabilities": CAPABILITIES,
        "persistent_worker": True,
    }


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
            source, output = Path(folder) / "input.audio", Path(folder) / "changed-voice.mp3"
            source.write_bytes(data)
            rate = 48000
            chain = (f"asetrate={int(rate * pitch)},aresample={rate},"
                     f"atempo={1.0 / pitch:.6f},highpass=f=80,lowpass=f=12000,{accent_filters[accent]}")
            result = await asyncio.to_thread(
                subprocess.run,
                ["ffmpeg", "-y", "-v", "error", "-i", str(source), "-vn", "-af", chain,
                 "-codec:a", "libmp3lame", "-b:a", "192k", str(output)],
                capture_output=True, text=True, timeout=300, check=False,
            )
            if result.returncode or not output.is_file() or not output.stat().st_size:
                raise RuntimeError((result.stderr or "FFmpeg failed")[-1200:])
            return Response(output.read_bytes(), media_type="audio/mpeg")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "تعذر تحويل ملف الصوت.") from None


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
        if not data or len(data) > 15 * 1024 * 1024:
            raise HTTPException(413, "الصورة فارغة أو أكبر من 15 ميجابايت.")
        image_data.append(data)
    audio_data = await audio.read(50 * 1024 * 1024 + 1) if audio else None
    if audio_data is not None and len(audio_data) > 50 * 1024 * 1024:
        raise HTTPException(413, "الحد الأقصى للصوت 50 ميجابايت.")
    subtitle_data = await subtitles.read(1024 * 1024 + 1) if subtitles else None
    if subtitle_data is not None:
        if len(subtitle_data) > 1024 * 1024:
            raise HTTPException(413, "ملف الترجمة أكبر من 1 ميجابايت.")
        try:
            subtitle_data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(400, "ملف SRT لازم يكون UTF-8.") from None
    try:
        video = await asyncio.to_thread(
            render_slideshow, image_data, audio_data, subtitle_data, aspect, seconds_per_image
        )
        return Response(video, media_type="video/mp4",
                        headers={"Content-Disposition": 'attachment; filename="ai-short.mp4"',
                                 "X-Video-Engine": "FFmpeg-Shorts-Assembler"})
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from None
