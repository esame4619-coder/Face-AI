"""Dedicated Chatterbox Multilingual inference worker.

Run this on a separate GPU host; do not load the model in the lightweight manager.
"""
import asyncio
import io
import os
import secrets
import tempfile
from pathlib import Path

import soundfile as sf
import torch
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import Response
from chatterbox.mtl_tts import ChatterboxMultilingualTTS

app = FastAPI(title="Chatterbox Arabic Voice Worker")
MODEL = None
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
MAX_REFERENCE_BYTES = 30 * 1024 * 1024


def check_key(authorization: str | None):
    expected = os.getenv("WORKER_API_KEY", "").strip()
    if expected and not secrets.compare_digest(authorization or "", f"Bearer {expected}"):
        raise HTTPException(401, "Invalid worker API key")


def get_model():
    global MODEL
    if MODEL is None:
        MODEL = ChatterboxMultilingualTTS.from_pretrained(
            DEVICE,
            t3_model=os.getenv("CHATTERBOX_MODEL_VARIANT", "v3"),
        )
        if hasattr(MODEL, "to") and str(MODEL.device) != DEVICE:
            MODEL.to(DEVICE)
    return MODEL


@app.get("/health")
async def health():
    return {
        "status": "online",
        "engine": "Chatterbox-Multilingual",
        "device": DEVICE,
        "model_loaded": MODEL is not None,
        "arabic_supported": True,
    }


def _generate(text: str, language_id: str, reference_path: str) -> bytes:
    model = get_model()
    with torch.inference_mode():
        waveform = model.generate(
            text,
            language_id=language_id,
            audio_prompt_path=reference_path,
            exaggeration=0.5,
            temperature=0.8,
            cfg_weight=0.5,
        )
    audio = waveform.squeeze(0).detach().float().cpu().numpy()
    output = io.BytesIO()
    sf.write(output, audio, model.sr, format="WAV", subtype="PCM_16")
    return output.getvalue()


@app.post("/generate")
async def generate(
    reference_audio: UploadFile = File(...),
    text: str = Form(...),
    language_id: str = Form(default="ar"),
    authorization: str | None = Header(default=None),
):
    check_key(authorization)
    text = text.strip()
    if not text or len(text) > 300:
        raise HTTPException(400, "Text must contain 1 to 300 characters.")
    if language_id not in ChatterboxMultilingualTTS.get_supported_languages():
        raise HTTPException(400, "Unsupported language.")
    data = await reference_audio.read(MAX_REFERENCE_BYTES + 1)
    if not data or len(data) > MAX_REFERENCE_BYTES:
        raise HTTPException(413, "Reference audio must be between 1 byte and 30 MB.")

    suffix = Path(reference_audio.filename or "reference.wav").suffix.lower()
    if suffix not in {".wav", ".mp3", ".flac", ".ogg", ".m4a"}:
        suffix = ".wav"
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix) as temp:
            temp.write(data)
            temp.flush()
            result = await asyncio.to_thread(_generate, text, language_id, temp.name)
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(503, "Chatterbox inference failed.") from error

    return Response(
        content=result,
        media_type="audio/wav",
        headers={"Content-Disposition": 'attachment; filename="cloned-voice.wav"'},
    )
