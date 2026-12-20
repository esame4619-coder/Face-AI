# General AI Agent Checkpoint

- Updated: 2026-12-15
- Working branch: `feature/shorts-studio-research`
- Last verified feature-branch commit at checkpoint creation: `245dcf9e3f8dcc83ad020b94088b57805f820013`
- Last completed implementation task: added a Worker Pool regression test for failover when a worker reaches its daily quota.
- Exact prior test: `pytest backend/tests/test_worker_pool.py` — 16 passed in 0.27s (reported in workflow run #18).
- Prior agent run created an isolated branch `agent/general-ai-49283282053`; its commit included generated Python bytecode/cache files. It was not merged into the working feature branch.
- Pull-request creation from GitHub Actions was rejected by repository policy: “GitHub Actions is not permitted to create or approve pull requests”. Do not change repository permissions; continue pushing isolated work branches and provide a compare link / report this blocker for owner action.
- Recent infrastructure fixes on the working feature branch:
  - Updated the autonomous workflow to read and maintain this checkpoint, continue from its exact next task, and reject staged Python/test cache artifacts.
  - Updated `.gitignore` to exclude `__pycache__/`, `*.py[cod]`, `.pytest_cache/`, coverage artifacts.
  - Updated `AGENTS.md` to make durable checkpoint updates mandatory at the end of every run and on interruption.
- Validation status: the checkpoint/ignore/workflow edits have been committed to the feature branch. Their CI validation is pending; do not claim these changes passed tests until the run completes.
- Known limitation: the GitHub Actions PR creation permission is still blocked at repository settings level; no permissions were changed.

## Next task (resume here)
1. Verify the latest feature-branch commit and read this checkpoint.
2. Confirm Python cache files are ignored and cannot be staged by the autonomous workflow.
3. Run `pytest backend/tests/test_worker_pool.py`; then run the broader backend test suite if the focused test passes.
4. Record exact results and update this checkpoint before moving to the next incomplete product task.
5. Continue the existing product priorities in `AGENTS.md`; preserve all six tools and do not merge to `main`.


## Six-robot orchestration status — 2026-12-15
- Added `.github/workflows/multi-robot-team.yml`: six independent matrix jobs, max-parallel 6, each bound to its own persistent `agent/robot-N-*` branch and `docs/robot-checkpoints/robot-N.md` memory file.
- Each robot is scoped to exactly one of the six original tools; each must test its own changes, record exact results/blockers/next task in its own checkpoint, and push only its lane branch. No robot may touch `main` or merge.
- The workflow requires repository Actions to be enabled and a valid free-tier `GEMINI_API_KEY` secret. The workflow-dispatch tool is not exposed in this session; triggering is via a push to this branch.
- The initial workflow commits did not yet return a GitHub Actions run in the commit-workflow-runs check. Do not claim any robot has started until a run appears and all six matrix jobs are observed as started.
- Next action: verify the Actions run for the checkpoint-triggering commit, then inspect all six job statuses and each persistent robot branch/checkpoint. If no run appears, the owner must enable GitHub Actions / configure the free key or start the workflow from the GitHub Actions UI.


## Quota-safe six-robot orchestration — 2026-12-15
- Updated commit: `563289d3ebd6880fbb8de1503311c045f7a9992b` on `feature/shorts-studio-research`.
- Changed `.github/workflows/multi-robot-team.yml`: matrix `max-parallel` reduced from 6 to 1 because all six jobs share the same free-tier Gemini API key and the prior run showed synchronized HTTP 429 quota failures. Added up to three attempts with a 90-second cooldown for transient 429/quota/503 errors.
- Evidence from failed run #49625771278: all six jobs failed while Gemini reported free-tier request/input-token quota exhaustion. Evidence from run #49639284855: five robots completed their task jobs; Robot 3 (Voice Cloning) failed on Gemini 429 quota exhaustion. This is a shared API quota limitation, not proof that the product tools themselves failed.
- Validation triggered for commit `563289d3ebd6880fbb8de1503311c045f7a9992b`: Shorts feature validation run #49646202542 is currently in progress; android-build job is running. No result claimed yet.
- The six-robot workflow itself has not yet been observed starting for this commit; do not claim the serialized matrix is validated until its Actions run appears and its jobs complete.
- Next task: inspect run #49646202542 to completion; confirm whether the multi-robot workflow starts; then inspect its first sequential robot job and verify that the retry/backoff works. Keep all changes on this feature branch and do not merge.


## Recovery execution — 2026-12-16
- Latest observed six-robot workflow run: #8, run ID 49639284855. Robot 3 reached Gemini CLI but failed after five attempts because Gemini returned HTTP 503 and HTTP 429 (free-tier input-token-per-minute quota); the other five matrix entries were skipped by the one-robot-per-slot selector.
- Exact evidence: job "Robot 3 — Voice Cloning", job ID 152881525093; final status exit code 1. No Robot 3 source changes were committed, and no voice-cloning inference was verified.
- Recovery change committed on `feature/shorts-studio-research`: `b3ee688fd400cfe9b9c4222484f69854b8c26ef0`. Updated `.github/workflows/multi-robot-team.yml` to try free-tier `gemini-2.5-flash-lite` then `gemini-2.5-flash`, with bounded 90s/180s retries per model for transient quota/service failures.
- Next action: run Robot 3 only using the `[robot-3-only]` checkpoint-triggered push. Verify the new workflow run and inspect its job logs before claiming progress. If both free models are quota-blocked, preserve the checkpoint and wait for quota reset; do not use paid services or claim work completed.

## Robot 3 recovery — 2026-12-16
- Latest execution failed before agent work because Gemini returned `ModelNotFoundError` for `gemini-2.5-flash-lite` (HTTP 404); this is not a voice-cloning source-code failure.
- Workflow model order corrected to `gemini-3.5-flash-lite`, then `gemini-2.5-flash`.
- Resume: run only Robot 3 on `agent/robot-3-voice-cloning`; inspect its own checkpoint and Chatterbox implementation, make a bounded code change, run tests, and persist the result. Do not claim real voice inference unless a live free worker completes it.


## Robot 3 dynamic-worker status fix — 2026-12-16
- Updated `backend/audio_engines.py` to health-probe dynamically registered `voice` and `songs` workers, not merely trust their heartbeat. The status API now reports registered/healthy dynamic-worker counts and marks an engine online only when a dynamic worker's `/health` endpoint confirms `status=online`.
- This fixes a UI-visible false-offline condition: the Flutter status card previously checked only `voice_clone.online` / `music_generation.online`, while the API exposed dynamic workers only as `dynamic_workers_available`.
- Added `backend/tests/test_audio_engine_status.py` for healthy and unhealthy dynamic-worker status aggregation.
- Commits on `feature/shorts-studio-research`: `ab1243c504542f6a08b0211a62eb777c953617a1` (implementation), `1299dabe33a1969d8038ee4f40c5a6b356547aef` (tests).
- Validation: test file added, but no GitHub Actions run is associated with the test commit yet; tests have not been executed in this environment. No live Chatterbox worker or voice inference was verified.
- Next: run focused audio status/dispatch tests and full backend suite; then address reusable Voice Profile persistence and UI selection. Keep all changes isolated; do not merge to `main`.


## Robot 3 voice quota accounting fix — 2026-12-16
- Updated `backend/worker_pool.py`: Chatterbox dynamic-worker quota reservations are now refunded when a generation attempt returns an error, invalid/empty non-audio output, or raises during the request. Successful valid audio keeps its quota charge. Refund is performed transactionally in SQLite and is bounded at zero.
- Added `backend/tests/test_voice_worker_quota.py` covering failed-generation refund and successful-generation quota retention.
- Commits: `390ac9552e7cfa740354eb45e78bf149aca122a9` (implementation), `3060cbc49dcf7511fe1d5613216d651e7ac5b836` (tests), followed by a test cleanup commit.
- Validation: tests are committed but have not been executed in this environment. No live Chatterbox worker or real voice generation has been verified.
- Next: run the focused voice quota and audio-engine status tests, then the backend suite; proceed to Voice Profile persistence only after reviewing authentication and Flutter client storage/selection. Keep the work isolated to Robot 3 and do not merge to `main`.


## Robot 3 automated regression workflow — 2026-12-16
- Added `.github/workflows/robot-3-voice-tests.yml` to run focused voice quota/audio-status tests and then the complete `backend/tests` suite on relevant feature-branch pushes or manual dispatch. Uses Python 3.11 and the repository backend requirements; no paid service or secret required.
- Added tests cover quota refund on failed Chatterbox attempts and retaining quota on successful valid audio.
- The workflow file was committed, but GitHub Actions has not yet returned a run for its commit; execution is unverified. Do not treat tests as passed.
- Current next task: inspect the Actions result when it appears; repair any failing tests; only then proceed with reusable Voice Profile storage/UI after checking user authentication and Flutter client architecture.


## Robot 3 reusable Voice Profiles — 2026-12-16
- Added `lib/voice_profile_store.dart`: app-private, on-device profile storage under the app documents directory. Profiles keep a display name, original sample filename, creation time, and a generated sample filename; manifest updates are written via a temporary file then renamed.
- Added validation: non-empty name (max 40 chars), supported audio extensions only, sample size 1–30 MiB, safe basename-only paths, and bounded sample reads. Delete removes both the selected profile metadata and its audio sample.
- Integrated into the Voice Cloning screen in `lib/main.dart`: load saved profiles when the screen opens, choose an existing profile, save the selected sample after explicit consent, and delete a selected profile after confirmation. Selecting a saved profile restores its audio bytes for the existing Chatterbox request; the sample is uploaded for each generation, but the user does not need to pick it from the gallery again.
- Important scope: profiles are stored locally on the same device only. They are not synced to the backend or other devices. This avoids placing personal voice samples in shared backend storage while the app currently has only a shared API-key authentication model and no per-user identity.
- Added `test/voice_profile_store_test.dart` for save/read round-trip, deletion, traversal protection, and invalid name/format/size rejection.
- Updated `.github/workflows/robot-3-voice-tests.yml` to run focused and full backend tests, then Flutter profile tests and static analysis for the voice implementation.
- Validation status: source and tests are committed, but GitHub Actions has not yet returned a run for the relevant commits. Flutter tests/analyzer and backend tests therefore remain unverified; no real Chatterbox worker or inference is online/confirmed.
- Next: inspect CI results and fix any compile/test failures; then verify voice profile UI on Android and test an actual Chatterbox generation with a live worker. Keep work on `feature/shorts-studio-research`; do not merge to `main`.


## Voice Profile save regression fix — 2026-12-16
- Inspected the failed Android/Flutter validation run #181 (run ID 49701343290), job `android-build`. `flutter analyze` passed with no issues, and the app smoke tests passed, but two Voice Profile tests failed because `VoiceProfileStore.load()` returns an immutable empty list and `save()` attempted to insert into it.
- Fixed `lib/voice_profile_store.dart` by copying loaded profiles into a mutable `List<VoiceProfile>.of(...)` before inserting the new profile.
- Fix commit: `62a6d11991df27f1903c2c3826ba59ccd1603041` on `feature/shorts-studio-research`.
- Validation after fix is pending; do not mark Voice Profile tests as passing until a new CI run confirms it. The earlier full Flutter run had 8 passing tests and 2 failing Voice Profile save/delete setup tests; delete itself was not the cause, because both failures occurred while creating the initial profile.
- No APK artifact or live Chatterbox inference has been verified in this step. Continue by checking the new Actions runs for this fix, then inspect audio router authentication and the Android build workflow.


## Audio worker status test correction — 2026-12-16
- Robot 3 voice-test workflow run #8 (run ID 49701864317) exposed one failing assertion in `test_audio_engine_status.py`: the test expects a registered-but-unhealthy worker to count as configured but offline. The implementation previously marked configured only when a health probe passed.
- Corrected `backend/audio_engines.py` so any registered dynamic worker marks the engine configured, while only a healthy worker marks it online. This preserves the important distinction between deployment/configuration and current reachability.
- Implementation fix commit: `64bc2819e75c4296050b7244af19204fad46228f` on `feature/shorts-studio-research`. CI rerun pending.
- The Voice Profile immutable-list fix is committed as `62a6d11991df27f1903c2c3826ba59ccd1603041`; its combined Android validation workflow was still running when this checkpoint was updated. Check its final result before claiming Flutter tests or Android build passed.


## Feature-branch APK validation enabled — 2026-12-16
- Reviewed `.github/workflows/build-apk.yml`: its push trigger previously targeted only `main`, so release APK builds were not automatically exercised for the protected development branch.
- Expanded the workflow push branches to include `feature/shorts-studio-research`, retaining `main` and the existing manual-dispatch option. No main-branch changes or merges were made.
- Workflow change commit: `db9b9b75830e68582159efffe92fb3b77a02ebb4`.
- This should trigger an isolated release APK build for the development branch; wait for the GitHub Actions run and uploaded artifact before claiming a build succeeded or providing an APK.
- Latest Robot 3 voice-test rerun after the audio status correction was still in progress at checkpoint time; inspect run #9 (ID 49701952113) for final focused tests, full backend suite, Flutter profile tests, and analyzer results.


## Full backend suite compatibility fixes — 2026-12-16
- Robot 3 workflow run #9 (ID 49701952113) passed the focused voice quota/audio-status tests, then the full backend suite reported 2 failures, 111 passed, 1 skipped.
- Failure 1: `backend/tests/test_api.py` still expected the old two-field audio status response. Updated it to assert the three dynamic-worker metadata fields and false/zero values when no workers are registered.
- Failure 2: `backend/tests/test_audio_worker_dispatch.py` still expected a failed first worker to consume quota. The quota-refund behavior is intentional; updated the assertion to expect zero use for the failed worker while the successful fallback worker remains charged.
- Test updates committed on `feature/shorts-studio-research`: `d9018d92b876c62cc113334e197f26273cecd3ca` and `27fc40052fe70c60dd8f3133f2a1851dd0159b3c`. CI rerun pending.
- APK release workflow run #162 (ID 49702016234) was observed in progress after enabling the feature-branch trigger. Check final status and artifact availability before claiming a release APK exists.


## Latest validation queue — 2026-12-16
- The follow-up Robot 3 test run for the latest compatibility fixes is queued as run #11, ID 49702099342; the general backend API suite is queued as run #241, ID 49702099579. The earlier run #10 was cancelled by a subsequent push before completion.
- Release APK workflow run #162, ID 49702016234, has completed Android scaffold creation and is currently installing Flutter dependencies. Analyze, widget tests, release APK build, and artifact upload have not yet run at last inspection.
- Do not claim final test success or APK availability until these runs complete and an APK artifact is listed.


## Robot 3 autonomous task dispatch — 2026-12-16
- User explicitly requested that one of the six specialist robots be started while this chat continues. Dispatched Robot 3 (Voice Cloning) only through the existing six-robot workflow; its concurrency group isolates it from other Robot 3 writers.
- Trigger commit message includes `[robot-3-only]`; workflow path trigger is `docs/AGENT_CHECKPOINT.md`. Robot 3 must continue from the current checkpoint and its own branch, make a bounded source improvement, run focused tests, and update `docs/robot-checkpoints/robot-3.md`.
- Do not merge its branch automatically. Inspect its run/job logs and resulting branch commit after completion.
- Latest validation observed before dispatch: Robot 3 voice test workflow run #11 (ID 49702099342) succeeded; general Backend API Tests run #241 (ID 49702099579) succeeded. Release APK run #162 (ID 49702016234) remained in progress at dependency installation; artifact list was empty at that moment.

## Manager continuation — 2026-12-16
- User requested continued implementation without interim progress reports.
- Launch the full six-robot matrix from the feature branch (not a Robot-3-only run). The matrix is intentionally serialized because the robots share a free-tier Gemini credential and parallel runs previously exhausted quota.
- Each specialist must resume only its own persistent lane, implement and test a bounded improvement, and save its own checkpoint. No merge to main and no paid services.
- Manager follow-up: inspect all six job outcomes, lane commits, and CI results; only report verified work and blockers.

## Music worker quota accounting — 2026-12-16
- Manager implemented a quota-accounting correction in `backend/worker_pool.py`: ACE-Step music generation now refunds the reserved daily job when submit, polling, task completion, download, URL validation, or audio validation fails. A successfully downloaded valid audio result remains charged.
- Added regression coverage in `backend/tests/test_audio_worker_dispatch.py` for unsafe download URL refund and explicit failed-task refund; updated failover expectations so the failed first worker is not charged and the successful worker is charged once.
- Implementation commit: `2b758ab23ba5c462c938123a813ca884108fad89`; test commit: `4d52a685ca7b9619e8b62d3c85a6034b0d5542f2`.
- Source and test files were fetched back from the feature branch and verified to contain the changes.
- Validation is pending: no workflow run was returned for the connector-created commits. Do not claim these new tests passed until CI is triggered and succeeds.
- Preserve feature branch isolation; do not merge to `main`.

## Worker-pool quota integrity — expanded — 2026-12-16
- Extended failure refunds beyond voice and music to the remaining quota-consuming dispatchers: image Face Swap, video Face Swap, and image enhancement.
- A reservation is now refunded on HTTP failure, empty response, or raised request/processing exception; only a successful non-empty output is charged. Existing worker ordering, capability routing, rotation, and failover remain unchanged.
- Updated regression coverage: image failover now expects the failed worker to be refunded; dynamic image failover expectation corrected; added explicit failed enhancement and video Face Swap refund tests. Music tests cover failed submit, failed task and unsafe download URL refunds; success tests continue to assert a single charge.
- Implementation commit: `38b936de96b73bf191ffc7beef6893311ed2c388`; regression test commit: `5974b016f7411a3e323c5960e0dbbe82c39c1874`.
- These commits and files are present on `feature/shorts-studio-research`. CI has not been triggered by connector-created commits; all new/updated tests remain pending execution. Do not mark as passing without a GitHub Actions result.


## Execution resumed — 2026-12-17
- Confirmed release APK workflow run #162 (ID 49702016234) completed successfully on `feature/shorts-studio-research`: Flutter analyze, Flutter widget tests, release APK build, and artifact upload all succeeded. Artifact `Face-AI-APK` exists (26,144,751 bytes; SHA-256 `f8c287b6d3f782c04a59251a329027759db1d039195e92d016622d1e10ee45f2`). This artifact is from commit `db9b9b75830e68582159efffe92fb3b77a02ebb4`, so it does not include later quota-refund changes.
- Confirmed Backend API Tests run #245 (ID 49894423181) succeeded on the quota-refund test commit; Robot 3 Voice Tests run #15 (ID 49894423096) also succeeded, including focused voice/audio tests, full backend suite, Voice Profile Flutter tests, and Flutter analyze.
- Latest quota-refund source/test commits: `38b936de96b73bf191ffc7beef6893311ed2c388` and `5974b016f7411a3e323c5960e0dbbe82c39c1874`. The run for the latter completed backend and Robot 3 tests successfully; Shorts validation and autonomous-agent runs were cancelled by subsequent pushes. APK needs a fresh build after final source changes.
- Six-robot orchestration evidence: latest observed matrix run #8 failed at Robot 3 due Gemini quota/service errors; other robot entries were skipped by the hourly selector. Do not describe all six robots as having completed work. Restart the matrix from this checkpoint and inspect each actual job; free-tier quota exhaustion remains a known blocker.
- Next task: validate all quota-refund regressions against the latest branch head, then run the Android release workflow on the final feature-branch commit and verify the uploaded artifact. Continue the six specialist lanes one at a time, persist each lane checkpoint, and never merge to `main`.


## Next execution order — 2026-12-17
1. Run the six specialist lanes in their serialized matrix. Each lane must first create its own checkpoint file if absent, then inspect its current branch before editing; never overwrite another lane's files.
2. Prioritize reproducible automated checks for the latest worker quota-refund changes: run the full backend suite and focused dispatch tests; fix regressions on this feature branch only.
3. Verify the six tool routes and their worker capability declarations. Clearly label a tool as unavailable when no real worker is registered; do not report mocked responses as successful inference.
4. After source and tests stabilize, trigger and verify a fresh Android release APK from this exact branch head. Retain the existing artifact as historical only.
5. If the free Gemini credential is missing/exhausted, record the precise blocker in the lane checkpoint and continue non-AI validation; do not loop endlessly or switch to paid services.


## Six-robot execution trigger — 2026-12-17
- User requested immediate continuation and activation of the six specialist robots.
- Trigger the existing quota-safe serialized matrix from this checkpoint update. All six robots must resume their own persistent lanes, inspect their own checkpoints, perform bounded implementation and tests, and persist exact outcomes.
- Manager must inspect the resulting Actions run and all six job outcomes before reporting. No merge to main, no paid services, and preserve all six original tools.


## Robot workflow recovery — 2026-12-17
- Inspected run #67. Robot 5 completed its audit and full backend tests (109 passed, 1 skipped), but made no source changes and did not verify real ACE-Step inference because no live GPU worker was provisioned.
- Robots 1, 2, 3, 4, and 6 failed before coding because the shared free Gemini key hit HTTP 429 input-token quota; their fallback gemini-2.5-flash is retired and returned HTTP 404 ModelNotFoundError.
- Corrected .github/workflows/multi-robot-team.yml in commit 7500a1773befa5c5b85c50fff4b9c13e3fd4bdf7: removed the retired fallback and reduced prompt size. Next verify whether the current free model quota is available, then resume each remaining lane without paid services.
- Android release workflow run #202 succeeded for branch commit 3f12e05be67d0738b770850e3d9ad362f84e27b6; artifact General-AI-APK uploaded (26,147,777 bytes; SHA-256 5c8acc73930e07bfc813b11489bdd3b586f8d3b10498e2ae9bc541e5e3784701). This APK corresponds to the source branch head before the workflow-only fix; rebuild after final source changes.


## Six-robot execution trigger — fresh run 2026-12-17
- User explicitly requested immediate execution and tangible results. This checkpoint-only commit triggers the existing serialized six-robot workflow on `feature/shorts-studio-research`.
- All six lanes are eligible; max-parallel remains 1 to protect the shared free Gemini quota. Each robot must inspect its persistent lane/checkpoint, make a bounded change, run relevant tests, and push only its own lane.
- Manager must verify the new Actions run, every robot job, lane commits, and exact tests. No claim of completion without evidence. No main-branch writes, merges, paid services, or real-inference claims without a live worker.


## Manager restart — 2026-12-18
- Refreshed the previously empty/stale Robot 1, 2, 3, and 6 lane refs by fast-forwarding them to the current feature-branch head `5fe396e1da362ecf8244a0b4c1b8a340e71bbbe3`; no robot commits were discarded. Robot 4 and 5 branches retain their existing isolated work and were not rewritten.
- Audited the latest scheduled matrix run #50267560707: only Robot 4 actually executed Gemini and committed a checkpoint/test improvement; Robot 5's task steps and Robots 1, 2, 3, and 6 task steps were skipped by the hourly selector. Green job conclusions for skipped jobs are not evidence of robot execution.
- Trigger a fresh full six-lane push run from this feature branch. Verify every specialist's task steps, commits, checkpoint, and tests. Preserve branch isolation; do not merge to main.
- After backend and tool checks stabilize, trigger a fresh Android release build from the final feature-branch source and verify the APK artifact.

## Worker registry hardening — 2026-12-20
- Hardened `backend/worker_registry.py`: reject local/private/reserved literal worker targets and localhost names, reject URL credentials/query/fragment, enforce known string capabilities, bound worker API-key length and reject control characters, and normalize malformed daily quota input into a clean validation error.
- Added fault-tolerant heartbeat TTL parsing with a 30-second minimum, 24-hour maximum, and 180-second fallback when the environment value is malformed. This prevents one bad deployment setting from taking dynamic worker discovery/status offline.
- Reworked `backend/tests/test_worker_registry.py`: moved the API-key non-disclosure regression into the test class (it was previously nested under the `__main__` guard and not collected), added coverage for local/private URL rejection, malformed capabilities/quotas, header-injection characters, and malformed heartbeat TTL.
- Commits on `feature/shorts-studio-research`: `dd1f8754102eb13d9eee52371eaec8bff0733cb8` (registry hardening), `3b6c4afcf6555b166953e68f3e8d7b74714d2e6a` (security regression tests), `4129e8a07f0425d2c6463e6536ed59237048e1c0` (correct test control-character literal), `4eb557106c74f4a997c41bf5f8f735175e4cec09` and `f633aa34e0a5765b69b1b267392d5bd0e7dbcddb` (safe TTL parsing), `16a9145dc689055dc0d56126ffe9a0fd916ebd07` (TTL regression test).
- Validation: first Robot 3 run #16 confirmed focused voice/audio tests passed (4 passed), then exposed one test-fixture escaping error in the full suite (118 passed, 1 failed, 1 skipped); the fixture was corrected in commit `4129e8a`. Subsequent CI for the corrected test and TTL changes is pending; do not mark the full suite green until the latest run completes.
- Known limitation: worker URL validation blocks localhost and non-global IP literals, but hostname DNS resolution is not pinned at registration time; retain network-level egress controls for deployments accepting worker registrations.
- Next: inspect the latest Backend API Tests and Robot 3 Voice Tests for the current branch head; repair any failure and rerun. Then verify Android release build and inspect all six robot jobs. No paid services, no main-branch writes, no merges.

## Worker-pool status resilience — 2026-12-20
- Added `_status_probe_concurrency()` in `backend/worker_pool.py`: malformed `POOL_STATUS_CONCURRENCY` now falls back to 10; configured values are clamped to 1–10, preventing a bad environment value from making the pool status endpoint fail.
- Added `test_status_probe_concurrency_is_bounded_and_tolerates_invalid_config` to `backend/tests/test_worker_pool.py` for malformed, zero, excessive, and valid values.
- Commits: `c56343f2f167b949b5de365e4f5fb90389d768b5` (implementation), `170a958ed03a7b4fbe71ebb59a6ee0d3da3e4e42` (regression test).
- Validation for the latest source/test commits is pending in GitHub Actions. The previous full-suite run exposed only the test-fixture escaping issue already corrected in `4129e8a`; latest run must confirm all registry and pool tests pass.
- Resume from current branch head and inspect Backend API Tests, Robot 3 Voice Tests, Shorts validation, Android release build, and all six specialist job outcomes. Do not merge or touch `main`.

## CI, robot quota, and app connection validation — 2026-12-20
- Robot root cause confirmed from GitHub Actions logs: all six jobs share the same free-tier Gemini credential; Gemini returned HTTP 429 for `generate_content_free_tier_requests` (daily limit 20), with the model reporting roughly 7.5 hours until reset. Robots 1, 2, and 3 failed on quota; Robot 4 was still running against the same exhausted quota; Robots 5 and 6 were queued. The autonomous developer hit the same quota. This is an external shared-key limit, not a Python/Flutter compile failure.
- Hardened `.github/workflows/multi-robot-team.yml`: keep the six isolated lanes serialized, enable matrix fail-fast so a quota failure cancels queued robots, and stop immediately on daily-quota HTTP 429 instead of spending minutes on futile retries. Only transient 503/network failures receive bounded retries.
- Hardened `.github/workflows/autonomous-agent.yml`: removed `docs/**` from its push paths to prevent checkpoint-only self-trigger loops; daily quota errors now stop immediately, while only transient service/network failures retry.
- Backend health diagnostics now use `has_workers()`, so live dynamically registered workers are visible even without `WORKERS_JSON`; malformed optional worker configuration is logged and returns a healthy liveness response with pool status false instead of taking `/health` offline. Added regression tests in `backend/tests/test_api.py`.
- Backend API Tests run #261 passed (compile step and full API test step successful) on commit `b6a9ee7b4a73ba9c11d95b6b9e5642e2c1f84af7`.
- Added reusable `lib/backend_url.dart` validation and integrated it into Settings: only HTTP/HTTPS backend base URLs are accepted; embedded credentials, query strings, and fragments are rejected. Added `test/backend_url_test.dart` for accepted/rejected cases.
- Current feature branch head: `fca1e8284b20ae7da72df042024a59406016e07c`. Latest Android release build #166 and Shorts validation build #226 are running against this head; prior APK runs were cancelled by newer commits and must not be treated as successful. Robot 3 focused test run #27 is queued. Do not claim a new APK until the latest build uploads its artifact and Flutter analyze/tests pass.
- No main-branch writes, merges, paid services, new secrets, or real-inference claims.
- Next: inspect run #166 and #226; fix Flutter analyze/test/build failures; confirm artifact upload. Then remove duplicate APK-build work from `.github/workflows/shorts-feature-check.yml` so future commits do not consume two Android builds. Resume the six robot lanes after the shared Gemini free-tier quota resets; first verify the new fail-fast workflow behavior and each lane's exact tests/commits.

## Voice worker deployment and build pipeline — 2026-12-20
- Fixed the Chatterbox Colab dependency mismatch in both `deploy/Chatterbox-Arabic-Colab-Worker.ipynb` and `deploy/Chatterbox-Voice-Worker-Colab.ipynb`: pin the compatible CUDA 12.6 trio `torch 2.7.1`, `torchvision 0.22.1`, and `torchaudio 2.7.1`; the Arabic notebook also verifies the exact versions after restart before loading Chatterbox.
- Added `backend/tests/test_colab_worker_notebooks.py` to protect the notebook JSON and compatible version pins. Backend API Tests run #262 passed, including Python compilation and the complete API test step.
- Robot 3 Voice Tests run #28 passed the focused voice/audio tests, complete backend suite, reusable voice-profile storage tests, and voice-profile static analysis.
- Android build run #166 is building the APK from app-source commit `fca1e8284b20ae7da72df042024a59406016e07c`. Flutter analyze and the complete Flutter widget test step both passed; APK compilation/upload is still in progress, so no new APK link is valid yet.
- Removed the duplicate APK build from `.github/workflows/shorts-feature-check.yml`; that workflow now validates Flutter analysis/tests only, while `.github/workflows/build-apk.yml` owns release APK generation.
- Current branch head: `8aea380197b2348469ced9852635065050fef68f`. The six-robot run #134 is still draining its old serialized matrix: Robots 1–4 failed on shared Gemini quota; Robot 5 is still executing; Robot 6 is queued. Quota-safe run #137 is waiting behind that older run. The new workflow has fail-fast and immediate 429 stop behavior.
- Next: verify APK run #166 completes and uploads `Face-AI-APK`; verify Shorts validation run #231 and Robot 3 Voice Tests #28 remain green; inspect Robot 5/6 results and then the queued quota-safe run #137. Do not claim a real Chatterbox inference until a live Colab worker completes a real synthesis request.


## General AI launcher branding correction — 2026-12-20
- Working branch: `agent/general-ai-branding-release-20261220`.
- Updated `.github/workflows/build-apk.yml` so the Android launcher label is exactly `General AI`, matching the in-app title and the owner's explicit product naming requirement. Renamed the uploaded GitHub Actions artifact from `Face-AI-APK` to `General-AI-APK`.
- Commit: `46f8d5564cd281d4c2118e67d420896aafb43e1e`.
- Validation: source diff reviewed; Android build/analyze/widget tests have not yet run for this commit. Wait for GitHub Actions and artifact upload before claiming a new APK.
- Infrastructure truth: the app's processing screens still read `backend_url` from local preferences; the backend Worker Pool auto-selects workers only after a manager URL is configured and a live manager plus registered workers exist. Dynamic registration/heartbeat is implemented, but no permanent free public manager or continuously running GPU workers are provisioned by repository code. Colab notebooks remain temporary and require sessions to be started; do not represent them as always-on or user-transparent hosting.
- Previous backend run #274 (ID `50639334783`) was cancelled during FFmpeg package installation before dependency installation, compilation, or pytest; no test result is claimed from that run.
- Next: validate this branding-only PR with Android Release workflow; then continue a separate bounded task to remove app-side manual worker selection while preserving secure manager configuration. Do not invent a hosted endpoint or add paid services.


## Automatic backend discovery — 2026-12-20
- Removed the manager URL text field and manual URL save flow from the General AI settings screen. All six processing routes (image Face Swap, video Face Swap/detection, Shorts render, image enhancement, voice cloning/song generation, and voice conversion) now resolve their base URL through `resolveBackendUrl()`.
- Added a public, non-secret discovery document at `backend-discovery.json` on `feature/shorts-studio-research`, fetched over the GitHub raw-content CDN. The app validates the discovered HTTPS/HTTP URL before use.
- Existing installations retain a backwards-compatible fallback to their previously saved `backend_url`; new installations do not need to enter one. The API key setting remains separate and is never published in the discovery document.
- Added focused tests for discovered URL normalization, legacy fallback, and the no-service error path.
- Important deployment blocker: the discovery document currently has an empty `manager_url` and status `awaiting_free_control_plane_deployment`. No manager/control-plane host or live GPU workers are deployed. The UI no longer asks the user to paste a manager URL, but AI processing cannot become live until a free control-plane endpoint and worker capacity are actually deployed and its URL is published in the discovery document. Do not claim real inference or a ready always-on service yet.
- Current code branch: `agent/general-ai-branding-release-20261220`; PR #26 remains open and unmerged into `feature/shorts-studio-research`. Do not merge to `main`.


## Large worker-pool expansion — 2026-12-20
- User clarified that the free server pool is intended to be large (>10 workers), not limited to two or three.
- Replaced the hard-coded three-worker failover cap with `POOL_MAX_FAILOVER`, default 25 and bounded to 1–100. All dispatch paths now use this limit (image Face Swap, enhancement, video Face Swap/detection, and audio/music routes).
- Added a regression test with 12 configured workers where the first 11 fail and worker 12 successfully completes the task; added tests for failover configuration bounds.
- Updated deployment documentation for large pools, dynamic registration, capability-specific routing, and per-worker quotas.
- Enabled backend API regression tests on pull requests targeting `feature/shorts-studio-research`; they previously ran only on pushes to main/development.
- Current PR head: `6603bdf5df80fb54c364d01095f847868817ea41` (PR #26). CI runs for Backend API Tests, Manager Docker Build Check, Deployment Config Check, and Android APK have been queued/in progress at checkpoint time.
- Existing dynamic registration supports adding more than ten workers, and stale workers are excluded after heartbeat TTL. This code change expands failover; it does not provision free GPU instances or make temporary Colab sessions persistent.

- Extended the optional static worker list in `deploy/AI-Studio-Manager-Colab.ipynb` from 10 to 100 entries. Dynamic self-registration remains the preferred way to add workers without maintaining a static list.
