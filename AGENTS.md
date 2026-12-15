# General AI — Autonomous Coding Agent Instructions

## Project continuity
- Repository: esame4619-coder/Face-AI
- Android app: Arabic General AI / استوديو الذكاء الاصطناعي
- Preserve all six existing tools and all working features.
- Read the latest commits and the current implementation before editing. Never restart or scaffold a replacement app over existing source.
- Current development branch: feature/shorts-studio-research
- Keep all agent work on a dedicated feature branch or pull request. Never push directly to main and never merge without the owner's explicit approval.

## Durable handoff / never lose project position
- The authoritative continuity file is docs/AGENT_CHECKPOINT.md. Read it at the start of every run and verify it against the actual branch before acting.
- At the end of every run, update that file with the current branch/commit, last completed task, exact changed files, exact test commands/results, unresolved blockers, and one precise next task with file paths.
- Work from the checkpoint's next task; do not restart completed audits or repeat already-passed tests unless relevant code changed.
- If a run is interrupted or blocked, save the exact stopping point and the smallest next action before exiting.
- Keep the checkpoint concise, factual, and committed with the work so the next run can resume after the chat/session ends.

## Mandatory safety rules
- Before editing, inspect git status, recent commits, changed files, and existing tests.
- Make small, focused commits. Do not overwrite concurrent changes; rebase or reconcile them.
- Never delete user data, secrets, model weights, app features, or stable releases.
- Never commit API keys, tokens, credentials, private voice samples, or generated personal data.
- Do not add paid APIs, paid hosting, paid GPU services, or subscriptions. If a task cannot be completed without a paid credential or service, stop and explain the blocker.
- Do not claim an AI feature works unless its real inference path has been exercised successfully.
- Use consent-based voice cloning only. Require the user to have permission to clone the reference speaker.

## Required development loop
1. Inspect the current repository and identify the highest-priority incomplete task.
2. Read relevant source files and tests before changing code.
3. Implement one bounded task at a time.
4. Run relevant backend tests, Flutter analyze, Flutter tests, and build checks where applicable.
5. Fix failures and rerun tests.
6. Commit changes to the feature branch and open/update a pull request with a concise report.
7. Continue to the next safe task without waiting for routine approval.
8. Stop and request owner approval before merging to main, changing secrets/permissions/billing, deleting data, or introducing any paid dependency.

## Current voice-cloning product requirement
The voice tool is voice cloning / text-to-speech from a user-provided reference sample:
- Upload or record a clean reference sample.
- Create and save a reusable voice profile, subject to consent and provider/model limitations.
- Enter arbitrary text and synthesize it using the reference speaker identity and vocal characteristics as closely as the model supports.
- Allow choosing supported speech language/locale (including Egyptian Arabic only if the selected model genuinely supports it).
- Save and replay generated audio.
- Do not present pitch/EQ effects or male/female/child presets as voice cloning.
- Verify the actual backend API contract and run a real inference test before marking this feature complete.

## Initial priority order
1. Audit and stabilize the existing six-tool app and current branch without regressions.
2. Complete the reference-sample voice cloning workflow end-to-end (UI, API, worker, persistence, output).
3. Verify FaceFusion image/video processing end-to-end.
4. Verify image enhancement model inference and fallback behavior.
5. Verify AI song generation end-to-end.
6. Complete Shorts Studio and integrate it without replacing existing video functionality.
7. Produce a release APK only after all relevant checks pass.

## Reporting
For each pull request, report: files changed, behavior implemented, tests actually run and their exact results, known limitations, and whether a real model inference was tested. Do not report planned tests as passed.
