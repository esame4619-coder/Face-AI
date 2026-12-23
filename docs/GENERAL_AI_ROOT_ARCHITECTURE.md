# General AI — Root Architecture and Build Contract

Status: implementation blueprint; no cloud host or coding-model provider is provisioned yet.
Owner-approved constraints: free/open-source first; no paid services, subscriptions, billing upgrades, destructive changes, or production deploys without explicit approval. Never modify or merge to `main`.

## 1. Product goal

Build one Android product with six preserved tools and one shared execution fabric:
1. Face swap for images.
2. AI video studio / Shorts editing.
3. Consent-based reference voice cloning and TTS.
4. Supported voice styles/effects and locale selection.
5. AI song generation.
6. Image enhancement and defect removal.

The platform must expose honest capability/availability states. A worker heartbeat is not proof that a model is loaded or that inference works.

## 2. Four-plane architecture

### A. Client plane
Flutter Android app. It submits jobs to the stable manager API, receives job IDs, polls/subscribes for state, and downloads outputs. It never stores worker URLs, worker registration secrets, or provider API keys.

### B. Control plane — existing Cloudflare Worker + Durable Object
Responsibilities: authenticated API gateway, worker registry, capability matching, leases, quotas, job routing, health/heartbeat expiry, retry/failover, and public discovery document.
- Keep this lightweight and GPU-free.
- Durable Object is authoritative for worker leases and quota counters.
- Never expose worker registration tokens to the app.
- Require HTTPS for remote workers. Permit plain HTTP only for explicitly configured private/local development networks; do not enable insecure public worker URLs in production.
- Do not place large media payloads in Durable Object storage. Use bounded proxying or object storage only after a free/approved storage choice is verified.

### C. Compute plane — independent specialist workers
Workers register declared capabilities, model/runtime version, device class, max concurrency, input limits, and health endpoint.
Initial lanes: FaceFusion, Chatterbox, ACE-Step, FFmpeg/media, image-enhancement.
Scheduling score:
`score = capability_match * health_weight * available_slots * quota_headroom / (latency_ewma + queue_penalty + failure_penalty)`
Reject workers with expired heartbeat, failed model readiness, unsupported input, exhausted quota, or incompatible version.
Use leases with expiry and idempotency keys. On timeout: mark attempt uncertain, query job status if supported, then retry only when idempotent or protected by an idempotency key. Do not blindly duplicate paid or long-running inference.
Persist job states: queued → leased → running → succeeded | failed | cancelled. Record attempt history and worker identity.

### D. Coding-agent plane — separate from product compute
A self-hosted coding agent (OpenHands is the current candidate, not yet installed) runs in a disposable workspace and works on the GitHub repository.
- Model provider is configurable (OpenAI-compatible base URL/model/key); no provider is assumed free or unlimited.
- Agent receives a short-lived/least-privilege GitHub credential restricted to repository contents and isolated `agent/*` branches where possible.
- Never pass Cloudflare deployment secrets, billing credentials, production registration secrets, or personal media to the coding agent.
- No Docker socket from the coding-agent container to the host; use an isolated runtime/sandbox.
- Network egress, shell time, tool calls, context/token budgets, concurrency, and workspace lifetime must be bounded.
- Every task: inspect → plan → patch → tests → diff review → checkpoint → push isolated branch. No merge/deploy/settings/secrets changes.
- A model smoke test must prove tool use and code editing before any autonomous run is enabled.

## 3. Core services and data contracts

### Agent Orchestrator
A small durable task coordinator owns the coding backlog, task locks, agent leases, retry policy, and checkpoint references. It is not itself an LLM. It invokes the configured agent runtime and records exact run outcomes.

### Worker Registry
Canonical worker record:
`worker_id, display_name, base_url, capabilities[], model_ids[], runtime_version, device_class, max_concurrency, active_jobs, quota_limit, quota_used, last_heartbeat_at, health_state, readiness_state, latency_ewma_ms, consecutive_failures`.
Secrets are stored separately and never returned by list/status endpoints.

### Job envelope
`job_id, idempotency_key, capability, input_ref, input_bytes, constraints, requested_quality, deadline_at, user_id, state, attempt, assigned_worker_id, output_ref, error_code, created_at, updated_at`.
Use opaque object references for large input/output media. Validate MIME by content, size, duration, dimensions, and codec before dispatch.

### Observability
Every request and attempt gets a correlation ID. Expose redacted structured logs, queue depth, worker readiness, heartbeat age, p50/p95 latency, success/failure rates, quota headroom, and failover count. Never log API keys, registration tokens, raw voice samples, or media contents.

## 4. Security and privacy invariants
- TLS for public traffic; authenticated manager endpoints; separate manager and worker-registration secrets.
- Hash/rotate secrets; redact them from logs and diagnostics.
- Validate worker callback signatures and bind job result to the active lease.
- Enforce per-user rate limits, upload limits, retention/cleanup, and consent for voice cloning.
- Treat uploaded media and model outputs as untrusted data.
- No arbitrary public worker URL fetching: protect against SSRF with scheme/host/IP validation and block loopback, link-local, metadata, and private ranges unless an explicit private-network deployment profile is used.
- No cross-user job/output access.
- Keep secrets out of Git, app bundles, discovery JSON, and agent prompts.

## 5. Hosting strategy: free-first, no hidden billing
1. Keep the existing Cloudflare control plane only after live health and auth checks pass.
2. Evaluate a single Always Free VM for the coding-agent coordinator/runtime only after region capacity, current eligibility, architecture compatibility, memory/disk, and signup requirements are verified. Do not create paid resources or upgrade the tenancy.
3. Do not assume a CPU VM can run a frontier coding model. The VM can host the agent runtime while a separately verified model endpoint supplies inference.
4. Specialist GPU workers remain opportunistic and temporary until a legitimate persistent free GPU host is proven. Colab notebooks are development/temporary workers, not 24/7 infrastructure.
5. If no genuinely free model endpoint supports coding/tool use, keep the agent disabled/manual rather than silently incurring charges.

## 6. Delivery sequence and acceptance gates

### Gate 0 — repository baseline
Verify branch head, app structure, existing six tool routes, current tests, discovery contract, and control-plane code. Preserve existing behavior.

### Gate 1 — control-plane verification
Run automated tests and live checks for `/health`, authenticated capabilities, registration, heartbeat expiry, quota accounting, readiness, routing, lease expiry, idempotency, and failover. A green health endpoint alone is insufficient.

### Gate 2 — compute worker contract
Add a common worker protocol and contract tests; adapt each engine without replacing it. Test worker death, stale heartbeat, quota exhaustion, malformed output, timeout, and duplicate delivery.

### Gate 3 — coding-agent host
Verify an approved free host and deploy a pinned agent runtime in isolation. Configure a model only after a smoke test proves coding/tool calling. First run read-only; then a test-only branch patch; then a bounded implementation task.

### Gate 4 — product end-to-end
For each of the six tools, test from Android through manager to a real worker and validate the returned file. Record worker ID, model/runtime, latency, and artifact. Never mark mocked inference as live.

### Gate 5 — release
Run backend tests, Flutter analyze/tests, Android release build, install APK, and regression checks for all six tools. Publish an APK only after the build artifact exists and is verified.

## 7. Explicit non-goals
- No claim of guaranteed 24/7 free GPU, ten always-on workers, or fixed daily job volume.
- No automatic account/key rotation to bypass provider quotas.
- No Gemini-only architecture.
- No coupling the coding agent to the inference worker pool.
- No automatic merge to `main`.
- No deletion/replacement of the existing six tools.

## 8. Persistent FFmpeg worker implementation\n- Added a dedicated CPU-only FastAPI worker image at `backend/Dockerfile.media-worker`; it does not install FaceFusion or GPU dependencies.\n- `backend/media_worker.py` serves `voice-effects` and `shorts`, requires a worker API key, self-registers with the stable Cloudflare control plane, and heartbeats every 45 seconds.\n- `docker-compose.media-worker.yml` requires a stable HTTPS origin and registration secret. Temporary tunnels are explicitly unsupported.\n- A CI workflow builds the isolated image and checks its live container health. This validates the image and service contract only; it does not provision a persistent VM or prove a public worker is registered.\n- Deployment remains blocked until a persistent host and stable HTTPS ingress are available. No temporary runtime or paid fallback is permitted.\n\n## 9. Current verified starting point
- Repository: `esame4619-coder/Face-AI`.
- Product development branch: `feature/shorts-studio-research`.
- Existing architecture notes: `docs/AGENT_PLATFORM_PLAN.md`, `docs/AGENT_CHECKPOINT.md`.
- Existing control plane: Cloudflare Worker + Durable Object; source and deployment instructions are in `cloudflare/`.
- Coding-agent runtime: not installed; OpenHands remains a candidate.
- Coding model/provider: not configured or verified.
- Specialist GPU capacity: no persistent free capacity verified.
- Therefore this document is a design contract, not a claim that servers or an AI brain are already running.
