"""Optional remote audio-model adapters for Chatterbox and ACE-Step.

The manager stays lightweight: heavyweight model runtimes run on separate workers.
"""
import asyncio
import json
import logging
import os
import sqlite3
from urllib.parse import urljoin, urlparse

import httpx
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from worker_pool import has_workers, dispatch_chatterbox, dispatch_ace_step

logger = logging.getLogger("mohtarif.audio")
router = APIRouter()
_MAX_REFERENCE_AUDIO = 30 * 1024 * 1024
_MAX_GENERATED_AUDIO = 100 * 1024 * 1024
_AUDIO_TIMEOUT = 900.0


def _engine_url(name: str) -> str:
    value = os.getenv(name, "").strip().rstrip("/")
    if not value:
        raise HTTPException(503, "محرك الصوت المطلوب غير متصل حاليًا.")
    if not value.startswith("https://") and not (
        value.startswith("http://127.0.0.1") or value.startswith("http://localhost")
    ):
        raise HTTPException(503, "عنوان محرك الصوت غير آمن أو غير صالح.")
    return value


def _auth_headers(name: str) -> dict[str, str]:
    key = os.getenv(name, "").strip()
    return {"Authorization": f"Bearer {key}"} if key else {}


async def _probe_audio_engine(url_name: str, key_name: str) -> dict:
    """Probe an optional remote audio worker without exposing its URL or secret."""
    base_url = os.getenv(url_name, "").strip().rstrip("/")
    if not base_url:
        return {"configured": False, "online": False, "static_online": False}
    headers = _auth_headers(key_name)
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.get(base_url + "/health", headers=headers)
            if not response.is_success:
                return {"configured": True, "online": False, "static_online": False}
            payload = response.json()
            return {
                "configured": True,
                "online": payload.get("status") == "online",
                "static_online": payload.get("status") == "online",
                "engine": payload.get("engine") or payload.get("engine_name"),
                "model_loaded": payload.get("model_loaded"),
                "device": payload.get("device"),
            }
    except Exception:
        return {"configured": True, "online": False}


def _resolve_audio_url(base_url: str, file_value: str) -> str:
    """Resolve ACE-Step's output URL without allowing cross-origin credential leaks."""
    result = urljoin(base_url.rstrip("/") + "/", str(file_value))
    try:
        base = urlparse(base_url)
        target = urlparse(result)
        same_origin = (
            target.scheme == base.scheme
            and target.hostname == base.hostname
            and target.port == base.port
            and not target.username
            and not target.password
        )
    except ValueError:
        # Malformed ports and bracketed hosts must fail closed as an unsafe URL.
        same_origin = False
    if not same_origin:
        raise HTTPException(502, "محرك الأغاني أعاد رابط ملف غير آمن.")
    return result

async def _probe_dynamic_workers(capability: str) -> list[dict]:
    """Check live registered workers; a recent heartbeat alone is not proof of health."""
    try:
        from worker_registry import registered_workers
        workers = registered_workers(capability)
    except (OSError, RuntimeError, sqlite3.Error):
        return []

    semaphore = asyncio.Semaphore(8)

    async def probe(worker: dict) -> dict:
        headers = {"Authorization": f"Bearer {worker['api_key']}"} if worker.get("api_key") else {}
        async with semaphore:
            try:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    response = await client.get(worker["url"] + "/health", headers=headers)
                    online = response.is_success and response.json().get("status") == "online"
                return {"name": worker["name"], "online": online}
            except Exception:
                return {"name": worker["name"], "online": False}

    return await asyncio.gather(*(probe(worker) for worker in workers))


@router.get("/api/audio-engines/status")
async def audio_engines_status():
    """Report configured and reachable static and dynamic audio workers without exposing secrets."""
    voice, music, dynamic_voice, dynamic_music = await asyncio.gather(
        _probe_audio_engine("CHATTERBOX_URL", "CHATTERBOX_API_KEY"),
        _probe_audio_engine("ACESTEP_URL", "ACESTEP_API_KEY"),
        _probe_dynamic_workers("voice"),
        _probe_dynamic_workers("songs"),
    )
    for state, workers, engine in (
        (voice, dynamic_voice, "Chatterbox-Multilingual"),
        (music, dynamic_music, "ACE-Step"),
    ):
        healthy = sum(1 for worker in workers if worker["online"])
        state["dynamic_workers_available"] = bool(workers)
        state["dynamic_workers_online"] = healthy
        state["dynamic_workers_registered"] = len(workers)
        if workers:
            # A registered worker means the engine is configured, even when its
            # live health probe currently fails. Keep configured and online distinct.
            state["configured"] = True
            state["engine"] = state.get("engine") or engine
        if healthy:
            state["online"] = True
    return {"voice_clone": voice, "music_generation": music}


@router.post("/api/voice-clone")
async def voice_clone(
    reference_audio: UploadFile = File(...),
    text: str = Form(...),
    language: str = Form(default="ar"),
    voice_type: str = Form(default="رجل"),
    consent_confirmed: bool = Form(default=False),
):
    """Generate speech in a consenting reference speaker's voice using Chatterbox."""
    if not consent_confirmed:
        raise HTTPException(403, "يجب تأكيد امتلاكك موافقة صاحب عينة الصوت قبل الاستنساخ.")
    if voice_type not in {"رجل", "امرأة", "طفل"}:
        raise HTTPException(400, "فئة الصوت غير مدعومة.")
    if language not in {"ar", "en", "da", "de", "el", "es", "fi", "fr", "he", "hi", "it", "ja", "ko", "ms", "nl", "no", "pl", "pt", "ru", "sv", "sw", "tr", "zh"}:
        raise HTTPException(400, "لغة توليد الصوت غير مدعومة.")
    text = text.strip()
    if not text:
        raise HTTPException(400, "اكتب النص المطلوب نطقه.")
    if len(text) > 300:
        raise HTTPException(413, "الحد الأقصى للنص في طلب واحد 300 حرف.")
    audio_data = await reference_audio.read(_MAX_REFERENCE_AUDIO + 1)
    if not audio_data:
        raise HTTPException(400, "عينة الصوت فارغة.")
    if len(audio_data) > _MAX_REFERENCE_AUDIO:
        raise HTTPException(413, "الحد الأقصى لعينة الصوت 30 ميجابايت.")

    files = {
        "reference_audio": (
            reference_audio.filename or "reference.wav",
            audio_data,
            reference_audio.content_type or "application/octet-stream",
        )
    }
    data = {"text": text, "language_id": language}
    if has_workers("voice"):
        try:
            audio, worker_name, media_type = await dispatch_chatterbox(
                audio_data, reference_audio.filename or "reference.wav",
                reference_audio.content_type or "application/octet-stream", data,
            )
            if not audio or len(audio) > _MAX_GENERATED_AUDIO:
                raise HTTPException(502, "ملف الصوت الناتج غير صالح أو أكبر من الحد المسموح.")
            return Response(content=audio, media_type=media_type, headers={
                "Content-Disposition": 'attachment; filename="cloned-voice.wav"',
                "X-Audio-Engine": "Chatterbox-Multilingual", "X-Worker-Name": worker_name,
            })
        except RuntimeError as exc:
            logger.warning("Dynamic voice workers unavailable; trying configured static worker: %s", exc)

    base_url = _engine_url("CHATTERBOX_URL")
    try:
        async with httpx.AsyncClient(timeout=_AUDIO_TIMEOUT) as client:
            result = await client.post(
                base_url + "/generate",
                headers=_auth_headers("CHATTERBOX_API_KEY"),
                data=data,
                files=files,
            )
            if result.status_code != 200:
                logger.warning("Chatterbox worker returned %s: %s", result.status_code, result.text[:1000])
                raise HTTPException(503, "محرك استنساخ الصوت لم يتمكن من إنشاء الملف.")
            if not result.content or len(result.content) > _MAX_GENERATED_AUDIO:
                raise HTTPException(502, "ملف الصوت الناتج غير صالح أو أكبر من الحد المسموح.")
            media_type = result.headers.get("content-type", "audio/wav").split(";")[0]
            if not media_type.startswith("audio/"):
                raise HTTPException(502, "محرك الصوت أرجع ملفًا غير صوتي.")
            return Response(
                content=result.content,
                media_type=media_type,
                headers={"Content-Disposition": 'attachment; filename="cloned-voice.wav"', "X-Audio-Engine": "Chatterbox-Multilingual"},
            )
    except HTTPException:
        raise
    except httpx.TimeoutException:
        raise HTTPException(504, "انتهت مهلة محرك استنساخ الصوت. جرّب مرة أخرى.") from None
    except httpx.HTTPError:
        logger.exception("Could not reach Chatterbox worker")
        raise HTTPException(503, "تعذر الاتصال بمحرك استنساخ الصوت.") from None


@router.post("/api/generate-song")
async def generate_song(
    prompt: str = Form(default=""),
    lyrics: str = Form(default=""),
    genre: str = Form(default="بوب"),
    mood: str = Form(default="حزين"),
    language: str = Form(default="مصري"),
    voice_type: str = Form(default="رجل"),
    instrumental: bool = Form(default=False),
    duration: int = Form(default=90),
):
    """Submit an ACE-Step task, wait for completion, and return the actual MP3 bytes."""
    if not 10 <= duration <= 600:
        raise HTTPException(400, "مدة الأغنية يجب أن تكون بين 10 ثوانٍ و10 دقائق.")
    if voice_type not in {"رجل", "امرأة", "طفل"}:
        raise HTTPException(400, "فئة صوت المغني غير مدعومة.")
    if not instrumental and not lyrics.strip() and not prompt.strip():
        raise HTTPException(400, "أدخل وصف الأغنية أو كلماتها.")
    if len(prompt) > 5000 or len(lyrics) > 20000:
        raise HTTPException(413, "وصف الأغنية أو الكلمات أطول من الحد المسموح.")

    language_code = "en" if "إنجليزي" in language else "ar"
    caption_parts = [
        prompt.strip(),
        f"Genre: {genre}",
        f"Mood: {mood}",
        f"Language and dialect: {language}",
        "Instrumental only, no vocals" if instrumental else f"Lead singer voice: {voice_type}",
        "Full arrangement, coherent intro, verses, chorus and ending.",
    ]
    payload = {
        "prompt": ", ".join(part for part in caption_parts if part),
        "lyrics": "" if instrumental else lyrics.strip(),
        "vocal_language": language_code,
        "audio_format": "mp3",
        "audio_duration": duration,
        "thinking": True,
        "use_format": False,
        "batch_size": 1,
        "model": os.getenv("ACESTEP_MODEL", "acestep-v15-turbo"),
    }
    if has_workers("songs"):
        try:
            audio_data, worker_name = await dispatch_ace_step(payload)
            if not audio_data or len(audio_data) > _MAX_GENERATED_AUDIO:
                raise HTTPException(502, "ملف الأغنية الناتج فارغ أو أكبر من الحد المسموح.")
            return Response(content=audio_data, media_type="audio/mpeg", headers={
                "Content-Disposition": 'attachment; filename="ai-song.mp3"',
                "X-Audio-Engine": "ACE-Step-1.5", "X-Worker-Name": worker_name,
            })
        except RuntimeError as exc:
            logger.warning("Dynamic music workers unavailable; trying configured static worker: %s", exc)

    base_url = _engine_url("ACESTEP_URL")
    headers = _auth_headers("ACESTEP_API_KEY")
    try:
        async with httpx.AsyncClient(timeout=_AUDIO_TIMEOUT) as client:
            submitted = await client.post(base_url + "/release_task", json=payload, headers=headers)
            submitted.raise_for_status()
            submitted_json = submitted.json()
            task_id = (submitted_json.get("data") or {}).get("task_id")
            if not task_id:
                logger.error("ACE-Step submission did not return task_id: %s", submitted.text[:1000])
                raise HTTPException(502, "محرك الأغاني لم يُرجع رقم المهمة.")

            deadline = asyncio.get_running_loop().time() + _AUDIO_TIMEOUT - 15
            task_result = None
            while asyncio.get_running_loop().time() < deadline:
                await asyncio.sleep(5)
                queried = await client.post(
                    base_url + "/query_result",
                    json={"task_id_list": [task_id]},
                    headers=headers,
                )
                queried.raise_for_status()
                entries = (queried.json().get("data") or [])
                if not entries:
                    continue
                entry = entries[0]
                status = entry.get("status")
                if status == 2:
                    logger.error("ACE-Step task failed: %s", str(entry.get("result", ""))[:1000])
                    raise HTTPException(503, "محرك الأغاني لم يتمكن من إكمال التوليد.")
                if status == 1:
                    raw_result = entry.get("result", "[]")
                    try:
                        parsed = json.loads(raw_result) if isinstance(raw_result, str) else raw_result
                    except json.JSONDecodeError:
                        parsed = []
                    if isinstance(parsed, list) and parsed:
                        task_result = parsed[0]
                    elif isinstance(parsed, dict):
                        task_result = parsed
                    break

            if not task_result or not task_result.get("file"):
                raise HTTPException(504, "محرك الأغاني لم يُنهِ التوليد في الوقت المحدد.")

            audio_url = _resolve_audio_url(base_url, str(task_result["file"]))
            audio_response = await client.get(audio_url, headers=headers)
            audio_response.raise_for_status()
            audio_data = audio_response.content
            if not audio_data or len(audio_data) > _MAX_GENERATED_AUDIO:
                raise HTTPException(502, "ملف الأغنية الناتج فارغ أو أكبر من 100 ميجابايت.")
            content_type = audio_response.headers.get("content-type", "audio/mpeg").split(";")[0]
            if not content_type.startswith("audio/") and content_type != "application/octet-stream":
                raise HTTPException(502, "محرك الأغاني أرجع ملفًا غير صوتي.")
            return Response(
                content=audio_data,
                media_type="audio/mpeg",
                headers={"Content-Disposition": 'attachment; filename="ai-song.mp3"', "X-Audio-Engine": "ACE-Step-1.5"},
            )
    except HTTPException:
        raise
    except httpx.TimeoutException:
        raise HTTPException(504, "انتهت مهلة توليد الأغنية. جرّب مدة أقصر أو خادمًا أسرع.") from None
    except httpx.HTTPError:
        logger.exception("Could not reach ACE-Step worker")
        raise HTTPException(503, "تعذر الاتصال بمحرك صناعة الأغاني.") from None
