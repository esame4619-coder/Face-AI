# General AI Coding Agent Host — Safe Free-First Preparation

Status: preparation only. No VM, paid resource, model endpoint, or autonomous agent has been provisioned.

## Separation and trust boundaries

- The coding agent is not an inference worker and must never be registered in the product worker pool.
- Run the agent in a disposable, non-root container/VM with a dedicated workspace.
- Do not mount the Docker socket, host home directory, SSH agent, cloud credentials, production environment files, or worker registration secrets.
- Give GitHub access only to this repository and prefer short-lived credentials. Scope writes to isolated agent/* branches where the GitHub installation/token model permits; otherwise use a manually supplied patch workflow.
- Require human review for branch pushes, PR creation, merges, deployments, workflow changes, and secrets/settings changes.
- Disable arbitrary network access where practical; allow only the model endpoint and GitHub endpoints required by the task.
- Enforce CPU, memory, disk, process, wall-clock, token, and tool-call budgets. Destroy the workspace after each task while preserving reviewed patches and logs.

## Free-host decision gate

Do not create a cloud tenancy or VM until the provider's current Always Free eligibility, home-region capacity, CPU architecture, RAM, disk, egress, and card/verification terms have been checked against the account's real billing details. Do not upgrade to a paid trial or create resources that can incur charges.

A small free CPU VM can host an agent runtime/orchestrator; it does not make a coding model free. The model endpoint must separately demonstrate:
1. OpenAI-compatible chat/tool-calling support (or a verified adapter).
2. Reliable function/tool calls and multi-step code-editing behavior.
3. Context size sufficient for repository tasks.
4. Published free quota and acceptable rate limits, with no billing fallback.
5. No requirement to send production secrets or private user media.

If these gates cannot be proven, keep autonomous execution disabled and use local/manual review. Never put a provider key in Git, mobile app assets, job payloads, or worker environment.

## First-run policy

1. Read-only repository inspection.
2. Create a disposable branch named agent/smoke-test-*.
3. Make one harmless documentation-only change.
4. Run the repository tests and inspect the complete diff.
5. Stop for human approval. No merge or deployment.

## Current implementation status

- Job lifecycle primitives are in backend/job_manager.py: per-user idempotency, atomic claims, capability filtering, expiring leases, token-bound worker ownership, bounded retries, and user-scoped reads.
- Contract tests are in backend/tests/test_job_manager.py.
- GitHub Actions runs the backend suite on pushes/PRs to the isolated infrastructure branch.
- The primitives are not yet exposed as public FastAPI routes or wired into every inference endpoint. Existing synchronous worker dispatch remains in place until API integration and regression testing are complete.
- OpenHands is a candidate runtime only. No image/version or model provider is assumed, and no agent is running.
