# General AI Agent Checkpoint

- Updated: 2026-12-15
- Working base: `feature/shorts-studio-research`; active isolated branch: `agent/ci-coverage-and-flutter-ignore-20261215`.
- Completed: added Flutter/Dart build-artifact ignores and configured Backend API Tests to run on development-branch PRs and isolated agent pushes.
- Exact files changed by this PR: `.gitignore`, `.github/workflows/backend-tests.yml`.
- Commits: `f29fefdbcc6ac6b79252f7e4c542b8285d8ca16f` (Flutter/Dart ignores), `a42be32bdae8c1a00f1775033481ae4913fddb75` (backend PR test trigger).
- Validation completed on PR #14 head `e0e56eae512483c3584c480d58b2b913153c3eea`: GitHub Actions Backend API Tests run #229, job `test`, completed successfully. `python -m py_compile audio_engines.py worker_pool.py worker_registry.py chatterbox_worker.py` passed; `pytest -q` passed: **110 passed, 1 deprecation warning, 0.77s**. FFmpeg and Python dependency installation also succeeded.
- The full suite includes Worker Pool tests. The standalone command `pytest backend/tests/test_worker_pool.py` was not separately invoked in this run; do not claim that exact command was run.
- `.gitignore` now excludes Python bytecode/cache, pytest/coverage, `.dart_tool/`, `.pub-cache/`, `.pub/`, `.packages`, and `build/`.
- PR #13's Manager Docker Build Check run #49222238902 succeeded; it is not evidence of full application AI inference. Its persistence regression test covers module reload against the same SQLite database, not a real container restart.
- Known limitations: PR #14 is still open and unmerged; GitHub Actions previously lacked permission to create PRs automatically. No repository permissions were changed. No APK build/artifact or real model inference was verified in this task.
- Android CI follow-up completed: updated `.github/workflows/build-apk.yml` to run on pushes to `main`, `feature/shorts-studio-research`, and `agent/**`, and on PRs targeting the development branch. Changed the generated Android launcher label to `General AI` and artifact name to `General-AI-APK`. Commit: `6d0dc0f5984f1dd2822c159c97b129d28020a4c4`.
- Android validation status: GitHub Actions Build Face AI APK run #159 (`49620419759`) was triggered by the isolated branch push. At checkpoint update time it was still running at `Setup Flutter`; dependency resolution, `flutter analyze`, `flutter test`, release APK build, and artifact upload were not yet confirmed. Do not call the APK ready until run success and artifact existence are verified.
- Next task: inspect run #159 until completion; if it fails, fetch logs, fix only the concrete failure, rerun, and verify the uploaded `General-AI-APK` artifact. Preserve all six tools; do not merge to `main`.
- Safety: no merge, no changes to `main`, no changes to PR #1 base, no paid services, secrets, permissions, billing, or data deletion.
