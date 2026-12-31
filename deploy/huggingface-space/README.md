---
title: General AI CPU Media Worker
sdk: docker
app_port: 7860
---

# General AI CPU Media Worker

This Docker Space runs the existing FFmpeg media worker and automatically
registers its HTTPS endpoint with the General AI Cloudflare manager.

It provides voice-effects (FFmpeg pitch/EQ conversion) and shorts (FFmpeg
slideshow assembly). These are real CPU media operations, not voice cloning,
generative video, FaceFusion, Chatterbox, or ACE-Step.

## Runtime limits

The free Hugging Face CPU Basic Space is a limited, sleep-capable CPU service.
It is not a permanent always-on host and does not provide a free GPU guarantee.
It is a no-card candidate for the two lightweight capabilities only. Do not
advertise FaceFusion/voice cloning/music generation as available from this Space.

## Configuration

The repository deployment workflow configures these Space secrets:
- GENERAL_AI_MANAGER_URL
- GENERAL_AI_WORKER_REGISTRATION_TOKEN
- GENERAL_AI_WORKER_API_KEY

It also sets WORKER_PUBLIC_URL from the Space ID. The worker registers the
capabilities voice-effects and shorts and sends a heartbeat every 45 seconds.
GENERAL_AI_WORKER_DAILY_JOBS is optional (default 5).

The Space must be public so the manager can reach its HTTPS worker endpoint.
Never put secret values in this repository or in public logs.
