# Persistent media worker checkpoint

Updated: 2026-12-23

## Branch and scope
- Branch: `infra/general-ai-agent-foundation`.
- Latest implementation commit: `5a90d1500d61140c4d7aad3353ee212953662382`.
- `main` was not modified and no pull request was merged.
- No temporary Colab, trycloudflare, or paid-host fallback is part of this deployment.

## Implemented
- `backend/media_worker.py`: standalone CPU-only FFmpeg service for `voice-effects` and `shorts`; worker API-key authentication; automatic registration to the stable Cloudflare control plane; 45-second heartbeats; re-registration after a missing worker record.
- `backend/Dockerfile.media-worker`: small Python 3.12 + FFmpeg image; does not install FaceFusion or GPU libraries.
- `docker-compose.media-worker.yml`: persistent restart policy, container healthcheck, and Caddy HTTPS gateway with persistent certificate/config volumes.
- `deploy/persistent-media-worker/.env.example` and README: stable DNS name, registration secret, worker API key, and persistent-host requirements.
- `backend/tests/test_media_worker.py`: health/capability and auth contract tests.
- `.github/workflows/persistent-media-worker.yml`: backend contract tests, isolated Docker image build, and live container health smoke test.
- Root architecture document updated to distinguish this CPU worker from GPU inference and to prohibit temporary tunnel deployments.

## CI status at checkpoint
- Push commit: `e04e2d6db33dbbf95402f58fdb59349a4f0e8a6a`.
- Persistent FFmpeg Worker CI run: `51236400113`, run number 3, status reported as pending when last checked. Job list was not yet returned by the GitHub connector.
- Backend contract tests run: `51236400061`, reported cancelled.
- Existing backend API workflow run: `51236397854`, reported failure; job details were not returned by the connector. Do not claim tests passed until logs or a later successful run confirm them.
- The worker image has not yet been verified by a completed CI run.

## Deployment truth / remaining blocker
- The Cloudflare control plane exists, but no persistent compute VM is verified or provisioned.
- The repository does not have verified OCI tenancy credentials, an available Always Free VM allocation, network/subnet identifiers, SSH key, or a stable DNS domain pointing to a persistent host.
- Caddy can provide durable HTTPS only after the host has a public IP and DNS points to it.
- Therefore the worker is implemented but **not online or registered**. Do not describe voice effects or Shorts as live until a persistent host is provisioned, CI passes, manager registry reports the worker online/ready, and real MP3/MP4 outputs are validated end to end.

## Next engineering steps
1. Inspect the pending Persistent FFmpeg Worker CI run and retrieve exact failure logs for any failed workflow.
2. Fix all test/build failures; do not hide or skip them.
3. Add an idempotent, no-paid-fallback persistent-host provisioning workflow only after the target tenancy/credentials and free capacity can be verified. Never silently create billable resources.
4. Verify public HTTPS, automatic registration, heartbeat recovery, capability routing, and real audio/video output through the manager.
5. Continue with the next specialist worker only after this lane is genuinely live.
