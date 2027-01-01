"""Hugging Face Spaces entrypoint for the General AI CPU media worker."""
import asyncio
import logging
import os
import re
from contextlib import suppress
from urllib.parse import urlparse

import httpx

from media_worker import app

logger = logging.getLogger("general_ai.hf_space_worker")
HEARTBEAT_SECONDS = 45
DAILY_JOBS_DEFAULT = 5


def _configuration():
    manager_url = os.getenv("GENERAL_AI_MANAGER_URL", "").strip().rstrip("/")
    registration_token = os.getenv("GENERAL_AI_WORKER_REGISTRATION_TOKEN", "").strip()
    worker_api_key = os.getenv("GENERAL_AI_WORKER_API_KEY", "").strip()
    space_id = os.getenv("SPACE_ID", "").strip()
    public_url = os.getenv("WORKER_PUBLIC_URL", "").strip().rstrip("/")
    if not public_url and "/" in space_id:
        public_url = "https://" + space_id.replace("/", "-") + ".hf.space"
    if not manager_url or urlparse(manager_url).scheme != "https":
        raise RuntimeError("GENERAL_AI_MANAGER_URL must be an HTTPS URL")
    if not registration_token or not worker_api_key:
        raise RuntimeError("Worker registration and API secrets are required")
    parsed = urlparse(public_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise RuntimeError("Set WORKER_PUBLIC_URL or provide Hugging Face SPACE_ID")
    raw_name = os.getenv("GENERAL_AI_WORKER_NAME", "") or (
        "hf-media-" + re.sub(r"[^A-Za-z0-9_.-]", "-", space_id.split("/")[-1])[:40]
    )
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{1,63}", raw_name):
        raise RuntimeError("GENERAL_AI_WORKER_NAME is invalid")
    try:
        daily_jobs = min(10000, max(1, int(os.getenv("GENERAL_AI_WORKER_DAILY_JOBS", str(DAILY_JOBS_DEFAULT)))))
    except ValueError:
        daily_jobs = DAILY_JOBS_DEFAULT
    return manager_url, registration_token, worker_api_key, public_url, raw_name, daily_jobs


async def _registration_loop():
    try:
        manager_url, registration_token, worker_api_key, public_url, name, daily_jobs = _configuration()
    except Exception as exc:
        logger.error("Worker auto-registration is not configured: %s", exc)
        return

    headers = {"X-Worker-Registration-Token": registration_token}
    payload = {
        "name": name,
        "url": public_url,
        "api_key": worker_api_key,
        "daily_jobs": daily_jobs,
        "capabilities": ["voice-effects", "shorts"],
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        registered = False
        while True:
            try:
                if not registered:
                    response = await client.post(manager_url + "/pool/register", json=payload, headers=headers)
                    response.raise_for_status()
                    registered = True
                    logger.info("Worker registration accepted by manager")
                else:
                    response = await client.post(
                        manager_url + "/pool/workers/" + name + "/heartbeat",
                        headers=headers,
                    )
                    if response.status_code == 404:
                        registered = False
                        logger.warning("Worker lease disappeared; retrying registration")
                    else:
                        response.raise_for_status()
                await asyncio.sleep(HEARTBEAT_SECONDS)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                registered = False
                logger.warning("Worker registration/heartbeat failed (%s); retrying", type(exc).__name__)
                await asyncio.sleep(HEARTBEAT_SECONDS)


@app.on_event("startup")
async def start_worker_registration():
    app.state.registration_task = asyncio.create_task(_registration_loop())


@app.on_event("shutdown")
async def stop_worker_registration():
    task = getattr(app.state, "registration_task", None)
    if task:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
