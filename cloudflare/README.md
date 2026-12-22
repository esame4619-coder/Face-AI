# General AI — Stable Free Control Plane

This is a lightweight Cloudflare Worker front door with a SQLite-backed Durable Object registry. It replaces the changing Colab manager tunnel URL with one stable `*.workers.dev` URL. It stores worker registrations, API keys, heartbeats, and daily quota counters outside Colab, so restarting the control plane does not erase the registry.

## What this solves — and what it cannot promise

- Stable HTTPS manager URL after the first Cloudflare deployment.
- Durable worker registry and UTC daily quota counters.
- Dynamic registration and 45-second heartbeat support.
- Health checks, capability reporting, quota-aware routing, and failover.
- FaceFusion image/video, video-face detection, image enhancement, Chatterbox voice cloning, and ACE-Step song routing.
- No GPU is needed by the control plane.

Free Colab runtimes are still temporary. They may disconnect, lose GPU access, or change their Quick Tunnel URL. The worker notebook must re-register after a restart. No legitimate free tier guarantees 24/7 GPU, 10 simultaneous workers, or 70 jobs every day. The gateway is persistent; the compute workers are not. Do not create extra accounts to evade provider limits.

The gateway accepts up to 90 MB per proxied request to leave headroom under the free edge request-body ceiling. This is intentionally below the app's older 100 MB video ceiling.

## One-time deployment

1. Create/sign in to a Cloudflare account and open **Workers & Pages**.
2. Install Node.js 20+ on a computer (or use the Cloudflare dashboard editor if preferred).
3. From the repository root, deploy this project:
   ```bash
   npx wrangler login
   npx wrangler deploy
   ```
4. Create two strong random secrets (at least 32 random characters each), then set them:
   ```bash
   npx wrangler secret put API_KEY
   npx wrangler secret put WORKER_REGISTRATION_TOKEN
   ```
   Use the first value as the app's manager API key. Use the second only in worker notebooks. Never commit either value or paste it into public chat.
5. Copy the deployed `https://general-ai-control-plane.<your-account>.workers.dev` URL. Verify `/health` returns `status=online`.
6. Update `backend-discovery.json` on the development branch with:
   ```json
   {
     "status": "online",
     "manager_url": "https://general-ai-control-plane.YOUR_ACCOUNT.workers.dev",
     "provider": "cloudflare-workers"
   }
   ```
   Keep `API_KEY` and `WORKER_REGISTRATION_TOKEN` out of this file. The app already keeps its manager API key separate from discovery.

## Register workers

For each worker notebook, use the stable manager URL and the registration token. The FaceFusion notebook registers capabilities `faceswap-image`, `faceswap-video`, `video-detect`, and `enhance`. Chatterbox registers `voice`; ACE-Step registers `songs`.

The registration request is:
```bash
curl -X POST "$MANAGER_URL/pool/register" \
  -H "Content-Type: application/json" \
  -H "X-Worker-Registration-Token: $WORKER_REGISTRATION_TOKEN" \
  -d '{"name":"facefusion-colab-1","url":"https://WORKER-URL","api_key":"WORKER_API_KEY","daily_jobs":7,"capabilities":["faceswap-image","faceswap-video","video-detect","enhance"]}'
```
Send `POST $MANAGER_URL/pool/workers/WORKER_NAME/heartbeat` with the same registration-token header every 45 seconds. A worker is removed from routing after 180 seconds without heartbeat.

## Verify before calling it live

- `GET /health` — public liveness.
- `GET /api/capabilities` — manager API key required.
- `GET /pool/registry` and `GET /pool/status` — manager API key required.
- `GET /api/audio-engines/status` — confirms voice/song workers are reachable.
- Run one real image face swap, one MP4 face swap, one enhancement, one Chatterbox generation, and one ACE-Step generation from the Android app. Check the returned media file and `X-Worker-Name` response header. A green health check alone is not proof of model inference.

## Current scope boundary

The edge gateway can route `voice-effects` and `shorts` only after a compatible worker advertising those capabilities is registered. The existing FaceFusion, Chatterbox, and ACE-Step notebooks do not provide those two endpoints yet. They must not be reported as live until a compatible FFmpeg worker notebook and real end-to-end tests are added.

The free edge control plane does not host GPU models and does not convert Colab into an always-on service. It gives the app one durable manager address and keeps worker state between temporary compute sessions.
