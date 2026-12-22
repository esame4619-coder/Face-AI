# General AI agent platform — implementation plan

## Decision
Use an agent runtime that can work against the existing repository, not unrelated prompt-only jobs.

- **Primary candidate:** OpenHands, self-hosted in an isolated Docker environment.
- **Repository of record:** GitHub; agents work on isolated feature branches and never merge to `main`.
- **Model interface:** configurable OpenAI-compatible endpoint (base URL + model). A local Ollama-compatible model can be evaluated for low-cost CPU use; hosted free endpoints are optional and quota-limited.
- **Execution boundary:** agent gets a disposable workspace and narrowly scoped GitHub token. It must not receive Cloudflare deployment secrets, billing permissions, or production worker-registration secrets.
- **Existing Cloudflare Worker:** remains the application control plane only. It is not a coding agent and does not provide GPU inference.

## Why the previous automation is being contained
The existing autonomous and six-robot workflows invoke Gemini CLI directly. Recent runs failed on free-tier 429 quota exhaustion; robot jobs share the same constrained provider quota. Retrying a daily quota failure does not create capacity. These workflows are now manual fallbacks rather than push/scheduled jobs, preventing routine commits from consuming model quota or runner time.

## Required runtime contract
1. Pin the agent runtime to a reviewed release; do not use `latest` in production.
2. Configure the model through `LLM_BASE_URL`, `LLM_MODEL`, and a secret API key. Never commit provider credentials.
3. Give the agent only a disposable checkout and permission to push a new `agent/*` branch.
4. Isolate Docker socket access from production infrastructure.
5. Bound tool calls, shell commands, network access, token budgets, and wall-clock time.
6. Run relevant backend tests and Flutter checks; record exact outcomes and stop on failures.
7. Never merge, change repository settings/secrets, add paid services, or deploy production without explicit approval.

## Model/provider policy
- Do not assume a free API has unlimited daily requests or supports coding/tool calling.
- Do not rotate accounts or keys to evade provider quotas.
- Prefer a provider adapter with configurable endpoints over hard-coded Gemini CLI calls.
- Local models reduce API charges but require real RAM/CPU/GPU and may be slower or weaker than hosted frontier models.
- Do not run an agent until a provider/model smoke test confirms tool calling and code-edit behavior.

## Separation of concerns

| Layer | Responsibility | Current state |
|---|---|---|
| Coding agent | Understand repo, edit code, test, checkpoint, open isolated branch | OpenHands selected as candidate; runtime/provider not installed |
| Control plane | Worker registry, heartbeat, quotas, failover | Cloudflare Worker deployed; live HTTP/worker checks remain |
| Inference workers | FaceFusion, Chatterbox, ACE-Step, FFmpeg | Code paths exist; persistent free GPU capacity is not established |
| Android client | Preserve six tools and connect to manager/workers | Existing app retained; release build and end-to-end checks remain |

## Next implementation sequence
1. Pin and deploy an isolated OpenHands runtime on a host the owner controls or an explicitly approved free host.
2. Select a genuinely available coding model/provider and verify its published limits.
3. Add a manual GitHub workflow invoking the runtime with a branch-scoped token.
4. Run a no-op repository inspection, then a small test-only change on an isolated branch.
5. Only after validation, migrate the six specialist lanes to tasks managed by one orchestrator.
6. Remove obsolete Gemini-specific workflows only after the replacement passes end-to-end validation.

## Current blocker
No OpenHands host or coding-model API credential is configured in this repository. Do not invent a free, always-on model endpoint or silently introduce a paid dependency. The manual Gemini workflows remain available as explicitly triggered fallbacks, but are no longer automatic.
