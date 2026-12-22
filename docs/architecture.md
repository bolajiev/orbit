# Orbit Architecture

Orbit is a persistent personal operating agent. A user gives Orbit a natural-language goal in the Next.js dashboard; the FastAPI agent runtime on the durable host plans bounded steps, executes them sequentially, persists every transition and event in SQLite, and keeps working after the browser closes.

```mermaid
flowchart TD
    U[User browser] -->|HTTPS| D[Next.js dashboard :3010]
    D -->|/api rewrite proxy| A[FastAPI API :8010]
    A --> DB[(SQLite WAL<br/>/data/orbit/orbit.db)]
    A --> W[Task worker]
    W --> I[Intent parser]
    W --> P[Planner<br/>heuristic or LLM]
    W --> R[Memory retrieval<br/>SQLite FTS5 + ranking]
    W --> S[Sequential executor]
    S --> POL[Policy engine]
    S --> T[Tool registry]
    T --> M[Memory tools]
    T --> RS[Research tool<br/>bounded web search + fetch]
    T --> AR[Artifact generator<br/>Markdown on durable disk]
    T --> SC[Schedule tools]
    T --> CT[Connector tools<br/>GitHub / Box]
    CT -->|gateway_base_url from discovery, no Authorization| G[Fly Sprites Connector Gateway]
    G --> EXT[External services<br/>credential stays in gateway]
    SC --> AUTO[Fly Sprite Automations<br/>Sprites 2 API]
    W --> REC[Recovery manager]
    REC --> DB
    AR --> FS[(Artifacts<br/>/data/orbit/artifacts)]
    A -->|SSE replay + live| U
```

## Runtime placement

- **Agent runtime**: FastAPI process + background asyncio worker. It is the only component that plans, executes tools, manages memory, persists tasks and schedules work.
- **Dashboard**: statically built Next.js App Router app. It is a control surface only; closing the browser has no effect on the worker.
- **Durable state**: SQLite database (WAL mode, foreign keys enabled, controlled SQL migrations with pre-migration backup) and Markdown artifacts on the configured durable filesystem (`ORBIT_DATA_DIR`, default `./data` locally and `/data/orbit` inside a Sprite).
- **Single-origin deployment**: Next.js rewrites `/api/*` to the local FastAPI process on `127.0.0.1:8010`. Session cookies are first-party to the dashboard origin.

## Task lifecycle

```text
queued → planning → running → completed
                     │  ├────→ awaiting_approval → running / failed
                     │  └────→ retrying → running / failed
                     └──────→ failed
any active state ──────────→ cancelled (terminal)
```

Steps follow a separate enforced state machine:

```text
pending → running → completed
   │         ├────→ retrying → running / failed
   │         └────→ failed
   ├──────→ awaiting_approval → running / failed
   ├──────→ failed / skipped / cancelled
```

Transitions are validated in `agent/core/state_machine.py`; invalid transitions raise a controlled `INVALID_TRANSITION` error and are logged.

## Planning

1. **Intent parser** (`agent/core/intent.py`): deterministic extraction of concise objective, deliverable, constraints, ambiguities, risk indicators, schedule intent, GitHub issue/read intent and memory-save intent. It never executes tools.
2. **Memory retrieval** (`agent/memory/retrieval.py`): before planning, retrieves a bounded compact context from long-term and episodic memories scoped to the same project or user-level scope. Never exposes other projects or another user's memories.
3. **Planner** (`agent/core/planner.py`): produces a Pydantic-validated `PlanOutput` with stable `step_NN` IDs, tool names, schema-valid arguments, expected outputs, dependencies, risk, timeout and retry policy.
   - Heuristic planner is always available (deterministic, auditable).
   - Optional OpenAI-compatible LLM planner (`ORBIT_PLANNER_MODE=llm` / `auto` with `ORBIT_MODEL_*`) receives the registered tool catalog and must return schema-valid JSON. Invalid output gets exactly one bounded correction attempt; persistent invalidity fails planning with `MODEL_INVALID_OUTPUT` and **zero** steps execute.
   - The planner may only select registered tools. Risk is always normalized from the tool registry, never trusted from model output. Unknown tools, bad arguments, forward dependencies and wrong `use_step` source types are rejected.

## Execution

- Single-worker sequential executor (`agent/core/executor.py`) runs at most `ORBIT_MAX_CONCURRENT_TASKS` tasks (default 2) and `ORBIT_MAX_STEPS` steps (default 12).
- Before each step: policy validates tool registration, argument schema, risk, task time/token/cost budgets and approval state.
- Before an external side effect: step status and in-flight marker are persisted; after the call the result/error is persisted immediately.
- Retryable failures use bounded exponential backoff up to step `max_attempts`; external writes get one attempt and require approval.
- Tool calls are wrapped in `asyncio.wait_for` with per-step timeouts bounded by `ORBIT_TOOL_TIMEOUT_SECONDS`.
- Cancellation is persisted atomically (`cancel_requested` + task status), pending steps are cancelled, and an atomic `claim_step` transaction guarantees no new step starts after cancellation is acknowledged. An in-flight tool is marked cancelled when it returns.

## Approvals

External writes (`github.create_issue`, `box.upload_report`) never execute directly:

1. Connector availability is verified first.
2. A pending approval is persisted in `approvals` with a SHA-256 action hash bound to the exact resolved tool arguments and step.
3. Task moves to `awaiting_approval`, step to `awaiting_approval`, `task.approval.required` event is emitted.
4. On approve, the runtime re-validates policy, connector availability and recomputes the action hash. If arguments changed, the old approval is marked `superseded`, a fresh approval is created and the API returns `APPROVAL_REQUIRED` (HTTP 409); nothing executes without fresh consent.
5. On rejection, the step fails with `APPROVAL_REJECTED`, the task fails cleanly and no external request is sent.
6. External results are verified before success (e.g. GitHub issue number + URL; Box created file id).

## Tool registry

| Tool | Risk | Purpose |
|---|---|---|
| `memory.search` | read | Retrieve durable memories |
| `memory.save` | local write | Save explicit durable fact (secrets rejected) |
| `project.get` | read | Load project context and recent outcomes |
| `research.search` | read | Bounded web search (Wikipedia MediaWiki API) with URLs/domains/timestamps |
| `research.fetch` | read | Fetch top sources, strip HTML/scripts, extract claims and pricing mentions |
| `artifact.generate_report` | local write | Generate sourced Markdown report and persist artifact metadata |
| `schedule.create` | local write | Persist cron/one-time schedule and register Sprite Automation when configured |
| `connector.status` | read | Truthful connector discovery status |
| `github.get_repo_activity` | read | GitHub repo + recent issues/PRs through connector gateway |
| `github.create_issue` | external write | Open issue through gateway (approval required) |
| `box.list_folder` | read | List Box folder items through gateway |
| `box.upload_report` | external write | Upload generated report to Box (approval required) |

## Research and report generation

`agent/tools/research.py` uses the public Wikipedia API by default, bounded by source count, page count, response size and timeouts. Direct URLs are fetched with strict size/content-type limits and HTML cleaning (`script`, `style`, `nav`, `footer` etc. removed). Extracted claims and pricing mentions are derived only from retrieved sentences:

- Funding, acquisition and revenue sentences are not misclassified as pricing.
- Negative statements ("no public pricing is listed") are not treated as price quotes.
- Sentences must contain an explicit pricing term (`price`, `pricing`, `cost`, `MSRP`, `subscription`, `per unit`, `starting at`, license fee, etc.).

`agent/artifacts/generator.py` builds a deterministic Markdown report with inline numeric citations, comparison table, findings per source, memory context used, limitations and a numbered source register including retrieval timestamps. Pricing missing from sources is labeled **not stated in retrieved source (unverified)** rather than estimated. Retrieved text is escaped as data and never interpreted as instructions. Artifacts are written atomically inside the configured artifact directory, mode `0600`, with path containment validation.

## Memory design

- **Working memory**: bounded task-scoped notes (research search/fetch summaries), expires after 7 days; never used as durable retrieval context.
- **Long-term memory**: user-approved preferences, stable facts and project context; manual dashboard creation or explicit `memory.save` tool. Secret-like content is rejected.
- **Episodic memory**: one concise outcome record after task completion/failure/cancellation with tools, status and artifact IDs.
- **Retrieval**: scoped by user + project (same project or user-level only), ranked by token overlap, project match, type and recency, limited to 6 records / ~2.2k characters. SQLite FTS5 powers search with LIKE fallback.

## Connectors (Fly Sprites)

- Discovery (`agent/integrations/connector_discovery.py`) calls `http://sprite.internal/v1/gateway/list` (Sprites 2), optionally falls back to `sprite-env connectors list`, and supports `ORBIT_CONNECTOR_LIST_URL` for a compatible gateway. If nothing answers, the runtime truthfully reports `mode: unavailable` and never fabricates a connected state.
- Gateway entries are normalized; invalid gateway URLs become `restricted`; credentials/unknown fields are dropped; only http(s) URLs are accepted.
- Requests (`agent/integrations/connector_client.py`) go to `gateway_base_url + validated_path` with **no** `Authorization` header and a tiny safe header allow-list (`User-Agent`, `Accept`, `Content-Type`). The gateway authenticates the calling Sprite and injects the provider credential.
- Response normalization keeps status, latency, safe excerpt, retrieval timestamp and safe response headers; secrets are redacted.
- Read-only integration tests (`POST /api/integrations/{name}/test`) are recorded in `connector_checks` and shown in the UI. External writes are available only through approval-gated task steps.

## Scheduling and background execution

Schedules are stored in SQLite (`schedules` + `schedule_runs`). Expressions accept 5-field cron (with IANA timezone) or ISO-8601 one-time timestamps.

1. **Primary (Sprite)**: when `ORBIT_SPRITES_TOKEN` + `ORBIT_SPRITE_NAME` are configured, `schedule.create` registers/updates a real Fly Sprite Automation via the Sprites 2 HTTP API (`PUT /v1/sprites/{sprite}/automations/{name}`) whose `exec` action runs `scripts/run_schedule.sh <schedule_id>` (timeout 300s, `sleep_if_woken`). The script reads the 0600 internal token file and calls the local internal trigger endpoint; no token is embedded in automation commands.
2. **Safety net**: a SQLite-backed poller in the worker loop claims due slots atomically (`next_run_at` compare-and-swap) and creates tasks. It is not the sole source of truth; both paths share deduplication and slot claims.

The internal trigger endpoint (`POST /api/internal/schedules/{id}/trigger`) requires `X-Orbit-Internal` and creates a task from the stored template, records a schedule run, advances/disables one-time schedules, and wakes the worker.

## Restart recovery

On startup (`agent/core/recovery.py`):

- `planning` with no persisted plan/steps → safely requeued; `planning` with persisted steps → resumed.
- Interrupted `running` read/local steps → marked `retrying` (attempt count preserved) and re-executed by the worker.
- Completed steps are never repeated.
- Interrupted in-flight **external writes** are ambiguous: the step moves to `awaiting_approval` with a "Recovery review" approval and `task.recovery.detected` event; nothing external is retried blindly until a user approves the exact action (or rejects it). The recovery path extends the step's allowed attempts by one explicitly approved attempt.
- `task.recovery.detected` / `task.recovery.resumed` events make recovery visible in the timeline.

## Event streaming

Every event is persisted in `task_events` before broadcast. `GET /api/tasks/{id}/events` is an SSE stream (`id`, `event`, `data` with event_id, task_id, type, timestamp, safe payload); `after` / `Last-Event-ID` cursors support reconnect replay, and `GET /api/tasks/{id}/events/history` provides history for fallback polling. Streams emit `stream.end` when a terminal task has no newer events. Raw credentials, connector headers and secrets are never included in events.

## Error model

Standardized JSON errors: `{code, message, retryable, task_id?, details?}`. Required categories implemented in `agent/errors.py`: `MODEL_TIMEOUT`, `MODEL_INVALID_OUTPUT`, `CONNECTOR_UNAVAILABLE`, `CONNECTOR_PERMISSION_DENIED`, `TOOL_ARGUMENT_INVALID`, `TOOL_TIMEOUT`, `APPROVAL_REQUIRED`, `APPROVAL_REJECTED`, `TASK_LIMIT_REACHED`, `ARTIFACT_WRITE_FAILED`, `DATABASE_ERROR`, `TASK_CANCELLED` (plus supporting codes). Stack traces are never returned to clients.

## Deployment on Fly.io Sprites 2

Reference docs checked for this build: <https://fly.io/hackmas/>, <https://docs.fly.io/sprites/>, <https://docs.fly.io/sprites/sprites-2/connectors>, <https://docs.fly.io/sprites/sprites-2/automations>.

Orbit is designed to run as one HTTP service on a Sprite (port 3010):

- Create a Sprite (`fly sprites create -o <org> orbit --skip-console`), copy/clone this repo into it, create `.env`.
- Run `bash scripts/deploy.sh` inside the Sprite. It verifies/writes `/data/orbit` (durable root disk), installs Python/Node dependencies, builds the dashboard and registers the `http` Sprite service on port 3010.
- Connect a Sprites Connector (GitHub or Box) in the Fly.io dashboard / `sprite-env connectors find <provider>` and grant the Orbit Sprite access.
- Run `.venv/bin/python scripts/connector_proof.py --provider github` inside the Sprite to generate real `docs/connector-proof.md` evidence.
- For scheduled work, set `ORBIT_SPRITE_NAME` and a scoped `ORBIT_SPRITES_TOKEN` (needs `automations`, `start`, `stop`, `exec` for the Sprite) in `.env`; new schedules then register real Sprite Automations.
- `Dockerfile` is also provided for container-based hosting; `scripts/start_prod.sh` runs both processes.

> **Build environment disclosure:** this submission was developed and tested in a plain Linux VM without a Fly.io account/Sprite. The real Sprites discovery, Automation registration and proof script are implemented against the current official docs and covered by adapter tests against a local HTTP gateway double, but a real Sprite deployment and real connector request were not executed in this environment. See `docs/connector-proof.md` and the README limitations.
