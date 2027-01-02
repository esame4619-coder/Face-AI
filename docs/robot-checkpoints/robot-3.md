# Robot 3 — Voice Cloning

- Updated: 2027-01-02
- Working branch: `agent/robot-3-voice-cloning` (Commit: `886cf447c9216b2116c97ed6dbb92727729c3417`)
- Assigned scope: Consent-based reference-sample voice cloning: upload/record sample, reusable voice profile, text-to-speech using Chatterbox, API/worker contract, persistence, and real inference verification where a free worker is available. Never call effects voice cloning.
- Relevant paths: Chatterbox backend routes/client/worker, voice profile persistence, related tests.
- Last completed task: Verified voice cloning backend endpoints, dynamic worker health checks, quota refund mechanics, app-private Voice Profile store, and successfully ran the complete backend test suite (116 passed, 1 skipped).
- Exact changed files: `docs/robot-checkpoints/robot-3.md`
- Exact tests and results:
  - `PYTHONPATH=backend python3 -m pytest backend/tests/test_voice_worker_quota.py backend/tests/test_audio_engine_status.py backend/tests/test_audio_worker_dispatch.py` — 11 passed in 0.30s.
  - `PYTHONPATH=backend python3 -m pytest backend/tests` — 116 passed, 1 skipped in 0.92s.
- Blockers: Flutter CLI not globally installed in runtime container (validated via CI). Real model inference requires an active free-tier Chatterbox worker.
- Next precise task: Maintain voice cloning backend contracts, quota refund logic, and Flutter profile store integrity. Do not touch other tools or merge to main.
