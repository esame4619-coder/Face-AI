# General AI — Stable Free Control Plane

This is a lightweight Cloudflare Worker front door with a SQLite-backed Durable Object registry. It replaces the changing Colab manager tunnel URL with one stable `*.workers.dev` URL. It stores worker registrations, API keys, heartbeats, and daily quota counters outside Colab, so restarting the control plane does not erase the registry.

## What this solves — and what it cannot promise

- Stable HTTPS manager URL after the first Cloudflare deployment.
- Durable worker registry and UTC daily quota counters.
- Dynamic registration and 45-second heartbeat support.
- Health checks, capability reporting, quota-aware routing, and failover.
- FaceFusion image/video, video-face detection, image enhancement, Chatterbox voice cloning, ACE-Step song routing, and a CPU FFmpeg worker for voice effects and Shorts assembly.
- No GPU is needed by the control plane.

Free Colab runtimes are still temporary. They may disconnect, lose GPU access, or change their Quick Tunnel URL. The worker notebook must re-register after a restart. No legitimate free tier guarantees 24/7 GPU, 10 simultaneous workers, or 70 jobs every day. The gateway is persistent; the compute workers are not. Do not create extra accounts to evade provider limits.

The gateway accepts up to 90 MB per proxied request to leave headroom under the free edge request-body ceiling. This is intentionally below the app's older 100 MB video ceiling.

## One-time deployment

The repository includes an automated GitHub Actions deployment. The owner authorizes the Cloudflare account once; subsequent deployment and discovery publication are automatic.

1. Create/sign in to a Cloudflare account. Create an API token with **Workers Scripts: Edit** permission for that account and copy the account ID from the Cloudflare dashboard.
2. In GitHub open **Face-AI → Settings → Secrets and variables → Actions → New repository secret**. Add these four secrets:
   - `CLOUDFLARE_API_TOKEN` — Cloudflare API token.
   - `CLOUDFLARE_ACCOUNT_ID` — Cloudflare account ID.
   - `GENERAL_AI_MANAGER_API_KEY` — manager key; use the same value in the Android app.
   - `GENERAL_AI_WORKER_REGISTRATION_TOKEN` — separate worker-registration secret; enter it only in worker notebooks.
   Generate two different random secrets of at least 32 characters. Never commit or paste secrets into public chat.
3. Merge PR #27 into `feature/shorts-studio-research` only after reviewing it. Then open **Actions → Deploy General AI Stable Manager → Run workflow** and choose `feature/shorts-studio-research`.
4. The workflow deploys the Durable Object, sets both Cloudflare secrets, extracts the `workers.dev` URL, and commits that URL to `backend-discovery.json` on the development branch. No manual tunnel URL copying is needed.
5. Verify the workflow output and open the published `/health` URL. The app discovers the URL from the development branch automatically.

Manual CLI alternative:
```bash
npx wrangler login
npx wrangler secret put API_KEY
npx wrangler secret put WORKER_REGISTRATION_TOKEN
npx wrangler deploy
```

The discovery document contains only the public manager URL and status. It must never contain either secret.

Example discovery payload:
```json
{
  "status": "online",
  "manager_url": "https://general-ai-control-plane.YOUR_ACCOUNT.workers.dev",
  "provider": "cloudflare-workers"
}
```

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

The repository now includes `deploy/General-AI-FFmpeg-Media-Worker.ipynb`, which serves `voice-effects` and `shorts` on a temporary CPU Colab session and registers both capabilities. It is not live until that notebook is started and the two routes return valid MP3/MP4 files. The Shorts renderer assembles supplied media with FFmpeg; it is not text-to-video or AI image animation.

The free edge control plane does not host GPU models and does not convert Colab into an always-on service. It gives the app one durable manager address and keeps worker state between temporary compute sessions.
