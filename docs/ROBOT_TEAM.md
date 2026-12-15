# General AI — Six-Specialist Team Plan

Updated: 2026-12-15

## Management model

The project is split into six isolated specialist lanes. Each lane has its own Git branch and GitHub issue. Specialists may change only their assigned tool. The project manager owns cross-tool API compatibility, shared Flutter navigation, integration tests, checkpoint updates, and final APK validation.

**Important execution truth:** creating a lane, issue, or branch does not start an independent coding process. At this checkpoint the six work lanes are provisioned, but no six independent coding agents have been verified as running. The existing scheduled General AI automation is a single autonomous workflow, not six separate agents. Never report an issue as implemented until its branch contains a reviewed code commit and passing relevant tests.

## Roster

| Specialist | Scope | Branch | Issue |
|---|---|---|---|
| 1 — Face Swap | FaceFusion image/video pipeline, audio preservation, multi-face, limits, worker errors | `agent/robot-1-faceswap` | #15 |
| 2 — Video Studio | Existing video studio and Shorts Studio, timeline, project persistence, export, RTL | `agent/robot-2-video-studio` | #16 |
| 3 — Voice Cloning | Consent-based Chatterbox reference sample, voice profile, TTS and saved audio | `agent/robot-3-voice-cloning` | #17 |
| 4 — Voice Styles | Voice categories, locale support, FFmpeg style effects; never mislabel as cloning | `agent/robot-4-voice-styles` | #18 |
| 5 — AI Songs | ACE-Step inputs, worker/API contract, generated audio and project persistence | `agent/robot-5-ai-songs` | #19 |
| 6 — Image Enhancement | EDSR/OpenCV DNN inference, Pillow fallback transparency, output validation | `agent/robot-6-image-enhance` | #20 |

All six branches were created from `feature/shorts-studio-research`. Each issue defines the strict scope, validation expectations, and delivery contract.

## Integration gate — manager only

1. Inspect each specialist branch diff against the feature base.
2. Reject cross-tool edits, secrets, paid dependencies, generated caches, and untested claims.
3. Run the specialist's focused tests and the full backend/Flutter checks where applicable.
4. Require a real inference result before marking any model-powered feature production-ready.
5. Integrate only compatible reviewed commits into a separate integration branch.
6. Run full regression tests and release APK build.
7. Never merge to `main` or merge any PR without the owner's explicit approval.

## Verified baseline at team setup

- Backend CI: 110 tests passed in workflow run #49471676579.
- Android workflow run #159: Flutter analyze, Flutter widget tests, Release APK build, and artifact upload all succeeded.
- APK artifact: `General-AI-APK`, artifact ID `16918606750`, about 26.1 MB.
- Existing implementation notes in README state that live Chatterbox and ACE-Step workers still need to be configured; no always-on free GPU pool is confirmed.
- FaceFusion image inference was previously exercised on CPU in Docker; this does not prove all video scenarios or hosted worker availability.
- Image enhancement may use EDSR when model weights are present, otherwise Pillow fallback; do not call the fallback AI super-resolution.
- APK success proves the Android package builds, not that all six AI engines are live.

## Next action

Provision actual independent coding executors for the six lanes (for example, separately authorized Codex/agent sessions or repository automation workers). Until then, the existing single autonomous workflow may pick one lane at a time; do not describe it as six concurrent agents.
