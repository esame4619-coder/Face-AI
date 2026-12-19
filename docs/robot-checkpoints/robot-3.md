# Robot 3 — Voice Cloning

- Updated: 2026-12-19
- Working branch: `agent/robot-3-voice-cloning`
- Assigned scope: Consent-based reference-sample voice cloning: upload/record sample, reusable voice profile, text-to-speech using Chatterbox, API/worker contract, persistence, and real inference verification where a free worker is available. Never call effects voice cloning.
- Relevant paths: Chatterbox backend routes/client/worker, voice profile persistence, related tests.
- Last completed task: Verified backend voice cloning endpoints, dynamic worker status aggregation, quota reservation and refund mechanisms on failures, and app-private reusable Voice Profile persistence.
- Exact tests and results:
  - `pytest backend/tests/test_voice_worker_quota.py backend/tests/test_audio_engine_status.py backend/tests/test_audio_worker_dispatch.py` — 11 passed in 0.33s.
  - `pytest backend/tests/` — 116 passed, 1 skipped in 0.81s.
- Blockers: Flutter SDK CLI tool not globally installed in current container environment (Flutter tests executed via CI workflow). Real model inference requires a live free Chatterbox worker.
- Next precise task: Keep voice cloning backend contracts, quota tests, and profile store robust against any future changes. Do not touch other tools or merge to main.
