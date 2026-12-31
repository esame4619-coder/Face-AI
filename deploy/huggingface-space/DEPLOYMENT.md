# Hugging Face CPU Space deployment

This deployment target intentionally covers only the two existing FFmpeg CPU
routes. It does not claim to provide GPU inference or always-on availability.

The GitHub Actions workflow creates/updates a public Docker Space and uploads a
minimal build context. A one-time Hugging Face write token and these repository
secrets are required:

- HF_TOKEN: Hugging Face token with permission to create and write Spaces.
- HF_SPACE_ID: target Space ID in owner/space-name form.
- GENERAL_AI_MANAGER_URL: existing Cloudflare manager HTTPS URL.
- GENERAL_AI_WORKER_REGISTRATION_TOKEN: existing worker registration token.
- GENERAL_AI_WORKER_API_KEY: a new strong key used by the media worker.

No payment card is part of this deployment workflow. Hugging Face may still
apply free hardware quotas, sleep policies, or account verification. The
workflow does not bypass those limits.

After deployment, verify all of the following before counting the worker live:
1. Space build reaches Running.
2. /health returns status=online.
3. Cloudflare /pool/registry shows the worker registered and online.
4. Cloudflare /api/capabilities advertises voice_effects and shorts_render.
5. Run real /api/change-voice and /api/shorts/render jobs through the app and
   validate the returned MP3/MP4 files.

A sleeping Space may be unavailable until it wakes. This is a best-effort free
CPU worker, not a permanent 24/7 worker and not a substitute for a free GPU host.
