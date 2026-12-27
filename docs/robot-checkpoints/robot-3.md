# Robot 3 — Voice Cloning

- Updated: 2026-12-27
- Working branch: `agent/robot-3-voice-cloning`
- Assigned scope: Consent-based reference-sample voice cloning: upload/record sample, reusable voice profile, text-to-speech using Chatterbox, API/worker contract, persistence, and real inference verification where a free worker is available. Never call effects voice cloning.
- Relevant paths: Chatterbox backend routes/client/worker, voice profile persistence, related tests.
- Last completed task: Re-verified backend voice cloning routes, dynamic worker health aggregation, quota refund resilience, app-private Voice Profile persistence, and passed all backend tests successfully (116 passed, 1 skipped).
- Exact changed files: `docs/robot-checkpoints/robot-3.md`
- Exact tests and results:
  - `python3 -m pytest backend/tests/test_voice_worker_quota.py backend/tests/test_audio_engine_status.py backend/tests/test_audio_worker_dispatch.py` — 11 passed in 0.42s.
  - `python3 -m pytest backend/tests/` — 116 passed, 1 skipped in 0.83s.
- Blockers: Flutter SDK CLI tool not globally installed in container environment (tested via CI workflows). Real model inference requires a live free Chatterbox worker.
- Next precise task: Maintain voice cloning backend contracts, quota refund logic, and Flutter profile store integrity. Do not touch other tools or merge to main.
