# Robot 3 — Voice Cloning

- Updated: 2026-12-19
- Working branch: `agent/robot-3-voice-cloning` (Commit: `999fb3e`)
- Assigned scope: Consent-based reference-sample voice cloning: upload/record sample, reusable voice profile, text-to-speech using Chatterbox, API/worker contract, persistence, and real inference verification where a free worker is available. Never call effects voice cloning.
- Relevant paths: Chatterbox backend routes/client/worker, voice profile persistence, related tests.
- Last completed task: Validated end-to-end voice cloning backend routes, dynamic worker health aggregation, quota refund resilience, app-private Voice Profile persistence, and ran full backend regression test suite.
- Exact changed files: None (working tree clean; verified persistence, worker quota handling, audio engine status aggregation, and Flutter Voice Profile store).
- Exact tests and results:
  - `pytest backend/tests/test_voice_worker_quota.py backend/tests/test_audio_engine_status.py backend/tests/test_audio_worker_dispatch.py` — 11 passed in 0.25s.
  - `pytest backend/tests/` — 116 passed, 1 skipped in 0.89s.
- Blockers: Flutter SDK CLI tool not globally installed in container environment (Flutter profile tests executed via CI workflow). Real model inference requires a live free Chatterbox worker.
- Next precise task: Maintain voice cloning backend contracts, quota refund logic, and Flutter profile store integrity. Do not touch other tools or merge to main.
