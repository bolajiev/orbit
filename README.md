# Orbit — Your work doesn't stop when you close the tab

**Orbit** is a personal operating agent built for **Fly.io Hack-mas 2026**. Give Orbit a natural-language objective; it retrieves relevant memory, produces a bounded structured plan, executes real tools step by step on a persistent runtime, records every event, and saves deliverables durably. It keeps working independently of the browser, recovers interrupted work, and pauses external writes for explicit, action-bound approval.

Built with **FastAPI + SQLite + Next.js (TypeScript) + Fly Sprites Connectors + Sprites Automations**.

![Orbit landing page](docs/screenshots/landing-hero.png)

*Close it. It keeps running.* [Full landing page](docs/screenshots/landing.png) · [Dashboard overview](docs/screenshots/overview.png)

## Build status — implemented vs pending

| Area | Status | Notes |
|---|---|---|
| Multi-step task runtime (intent → plan → policy → executor → events) | **Implemented & tested** | 12-step bound, retries, cancellation, SSE + history |
| Persistent SQLite state, migrations, WAL, ownership checks | **Implemented & tested** | Durable filesystem paths configurable |
| Memory: long-term, episodic, working; FTS5 retrieval; dashboard controls | **Implemented & tested** | Scoped retrieval; secret rejection; delete |
| Research tool + sourced Markdown report generator | **Implemented & tested** | Real Wikipedia API research, citations, retrieval timestamps, unverified pricing labels |
| Sprites Connector discovery + gateway client + GitHub/Box tools | **Implemented & tested against local gateway double** | Real gateway URLs come only from discovery; no Authorization header from Orbit |
| External write approval binding (GitHub issue, Box upload) | **Implemented & tested** | Exact-argument hash binding, supersede on change, reject flow |
| Schedules: SQLite + Sprite Automation registration + internal trigger | **Implemented & verified live** | Real Sprite Automation registered and ran (exit 0 → task completed); SQLite poller safety net |
| Restart recovery (safe read retry, ambiguous external write review) | **Implemented & tested** | Completed steps never repeated |
| Next.js dashboard + industrial landing/auth system (7 sections, real SSE timeline, mobile) | **Implemented & tested** | 13 Playwright browser tests |
| **Fly.io account + first app on Fly Machines** | **Live** | <https://orbit-personal-agent.fly.dev> — deployed 2026-12-22, machine restarted and volume persistence verified |
| **Real Fly.io Sprite deployment** | **Live & verified** | Sprite `orbit-agent` at <https://orbit-agent-cafba.sprites.app> — service `http` on port 3010, cold restart persisted SQLite, artifacts, memories, schedules and connector state |
| **Real Sprites Connector used** | **Live & verified** | Custom API connector `fly-machines` (Fly.io Machines API) through the Sprites gateway; real authenticated `HTTP 200`; evidence in [docs/connector-proof.md](docs/connector-proof.md) |
| **Real Sprite Automations** | **Live & verified** | Scheduled via Sprites 2 API; two daily automations ran naturally at `2026-12-27T09:00Z` (exit 0), including demo task `tsk_1a7222f9aeff46e5`; persistence verified after cold restart |
| Published repo / social post / official submission | **Repository live; social post + form pending** | Code: <https://github.com/bolajiev/orbit> · form: <https://docs.google.com/forms/d/e/1FAIpQLSfyfa0GMCBakU0rt54H54aFKYaVroS7R0yL96fNtbItREuRxg/viewform> · checklist and prefilled answers: [docs/submission.md](docs/submission.md) |

> **Competition status:** Orbit is live on a real **Fly.io Sprite** (and a Fly.io Machine). A real Sprites Connector (`fly-machines`) performed an authenticated gateway request with HTTP 200, real Sprite Automations ran naturally (exit 0) on 2026-12-27, and the code is public at <https://github.com/bolajiev/orbit>. The [official submission form](https://docs.google.com/forms/d/e/1FAIpQLSfyfa0GMCBakU0rt54H54aFKYaVroS7R0yL96fNtbItREuRxg/viewform) is live. What remains is sharing the demo tagging **@flydotio** and submitting the form before the deadline. See [docs/submission.md](docs/submission.md), [docs/connector-proof.md](docs/connector-proof.md), and [Known limitations](#known-limitations).

## Live Fly.io deployment (first app)

- **App:** `orbit-personal-agent` (org `johnn-562`) · **URL:** <https://orbit-personal-agent.fly.dev>
- **Machine:** `9080e60eead578` — shared-cpu-1x, 1GB RAM, region `fra` (Frankfurt), auto-stop/auto-start enabled
- **Volume:** `orbit` (1 GB) mounted at `/data/orbit` for SQLite state and artifacts
- **Secrets:** `ORBIT_SESSION_SECRET` and `ORBIT_INTERNAL_TOKEN` stored as Fly secrets; `ORBIT_APP_ENV=production`, `ORBIT_COOKIE_SECURE=true`
- **Health check:** `GET /api/health` passing (`1 total, 1 passing`)
- **Smoke test on the live Machine:** registered an account, created a project/memory/task, completed a 3-step run, downloaded the 1.3 KB Markdown artifact; restarted the Machine and confirmed login, completed task, artifact download and episodic memory persisted on the volume.
- **Redeploy future changes:** `fly deploy -a orbit-personal-agent`

### Live Fly.io Sprite (competition runtime)

- **Sprite:** `orbit-agent` (organization `johnn-562`; official Fly.io account `jimohvictor2007@gmail.com` is admin) · **URL:** <https://orbit-agent-cafba.sprites.app>
- **Live demo account:** `demo@orbit.local` / `orbit-demo-2026` (shared public demo workspace seeded through the real API; contains no personal data)
- **Service:** `http` on port 3010 (`scripts/start_prod.sh`), public URL auth, auto-restart always
- **Runtime:** Ubuntu 26.04, Python 3.14.8, Node v26.10.0, Next.js standalone build; durable data at `/data/orbit` on the Sprite root disk
- **Connector:** custom API connector `fly-machines` (provider `custom_api`, connection `IdRdhCs1HwVM7h6WM7o50Q`), least-privilege policy `name_prefix=orbit-agent`, `allowed_endpoints=["/apps/orbit-personal-agent/machines"]`; credential stored encrypted in the Sprites gateway, never in Orbit
- **Connector proof:** `scripts/connector_proof.py --provider fly-machines` inside the Sprite re-run 2026-12-27T23:54Z → HTTP 200 in 370 ms; full redacted evidence in [docs/connector-proof.md](docs/connector-proof.md); screenshots `docs/screenshots/sprite-integrations.png` and `sprite-connector-task.png`; live `POST /api/integrations/fly-machines/test` returned HTTP 200 (`custom api items=1`, 2026-12-27T23:55:56Z); tasks `tsk_71c0ee383392497c`, `tsk_1986a865e17c4c92` ran `connector.read` with upstream HTTP 200
- **Automations:** schedules `sch_0f78898892ca4fe9` and `sch_093668d529824003` registered real Sprites Automations (`orbit-sch_0f78898892ca4fe9`, `orbit-sch_093668d529824003`; `0 9 * * *` UTC, exec `/bin/sh -c '/opt/orbit/scripts/run_schedule.sh …'`); `fly sprites automations run` returned exit 0 and created task `tsk_ec36bb2edfc643f6`; natural ticks fired at `2026-12-27T09:00Z` (exit 0) and demo schedule task `tsk_1a7222f9aeff46e5` completed with a deliverable
- **Cold restart test:** `fly sprites stop --cold` → `fly sprites start --cold` → health 200, login OK, previous task/artifact/memory/schedule/automation all intact

The Sprite deployment script was executed end-to-end on the Sprites 2 base image; `deploy.sh` now also copies Next.js `.next/static` and `public` into the standalone bundle (fixed during live deployment). The Fly.io Machine deployment remains available separately at <https://orbit-personal-agent.fly.dev>.

## Screenshots

| Task detail — plan, approvals, deliverables | Report viewer (sourced Markdown) |
|---|---|
| ![Task detail](docs/screenshots/task-detail.png) | ![Report preview](docs/screenshots/report-preview.png) |

| Landing page | Login |
|---|---|
| ![Landing page](docs/screenshots/landing.png) | ![Login](docs/screenshots/login.png) |

| Live Sprite — real connector connected | Live Sprite — connector.read task through gateway |
|---|---|
| ![Sprite integrations](docs/screenshots/sprite-integrations.png) | ![Sprite connector task](docs/screenshots/sprite-connector-task.png) |

| Integrations (truthful local status) | Memory | Deliverables |
|---|---|---|
| ![Integrations](docs/screenshots/integrations.png) | ![Memory](docs/screenshots/memory.png) | ![Deliverables](docs/screenshots/deliverables.png) |

| Tasks | Projects | Settings |
|---|---|---|
| ![Tasks](docs/screenshots/tasks.png) | ![Projects](docs/screenshots/projects.png) | ![Settings](docs/screenshots/settings.png) |

| Login | Mobile overview | Mobile task |
|---|---|---|
| ![Login](docs/screenshots/login.png) | ![Mobile overview](docs/screenshots/mobile-overview.png) | ![Mobile task](docs/screenshots/mobile-task.png) |

## Demo video

▶ **[docs/demo/orbit-sprite-demo-voice/orbit-sprite-demo-voice.mp4](docs/demo/orbit-sprite-demo-voice/orbit-sprite-demo-voice.mp4)** — 2-minute live-Sprite demo with **on-device voiceover and original background music** (burned-in captions; 1440×900, 25 fps, H.264 + AAC):

1. Landing page → sign in to the live Sprite workspace at `orbit-agent-cafba.sprites.app`.
2. Overview of the persistent runtime, projects, deliverables and schedules.
3. Integrations: real Sprites Connector `fly-machines` connected through the gateway; **Test connection** returns HTTP 200.
4. A completed `connector.read` task showing the authenticated gateway request and HTTP 200 in its persisted timeline.
5. Submit a new research objective live → five real steps complete (memory search, project context, Wikipedia search/fetch, sourced report generation).
6. Open the generated report with citations, inspect Deliverables, and see the registered Sprite Automation (`0 9 * * *` UTC).

Narration is generated locally with **Kokoro-82M** (`af_heart`); the music bed is an original locally synthesized electronic score looped and mixed beneath the voice. No cloud TTS or third-party music was used. The HyperFrames project, narration timings and rebuild instructions are in [docs/demo/orbit-sprite-demo-voice/](docs/demo/orbit-sprite-demo-voice/).

▶ **[docs/demo/orbit-sprite-demo.mp4](docs/demo/orbit-sprite-demo.mp4)** — earlier silent captioned version of the same live-Sprite recording (no audio).  
▶ **[docs/demo/orbit-demo.mp4](docs/demo/orbit-demo.mp4)** — earlier 82-second silent capture of the local VM runtime (no connector gateway, so it truthfully shows *gateway unavailable*). The full scene-by-scene narration script is in [docs/demo-script.md](docs/demo-script.md).

## Product overview

Orbit is not a chatbot with a task list. Its primary product is a **persistent agent runtime**; the dashboard is the control surface for submitting objectives, inspecting real execution, approving sensitive actions, managing memory and retrieving deliverables.

Core capabilities:

- **Task execution** — natural-language objective → structured validated plan → bounded sequential steps → recorded outcomes → retry recoverable failures → final deliverable; cancellation persisted atomically.
- **Persistent memory** — user-approved long-term preferences/project facts, episodic task outcomes, expiring working notes; full-text search, ranking and scoped retrieval before planning; inspect/search/delete in the dashboard; secrets rejected.
- **Background execution** — work continues with the browser closed; state persisted before/after every step; restart recovery; SQLite schedules + Sprite Automations registration when configured.
- **Connected tools** — real Sprites Connector discovery and gateway calls for GitHub (repo activity read, issue create with approval) and Box (folder list, report upload with approval); credentials never enter Orbit.
- **Deliverables** — Markdown reports with inline citations, retrieval timestamps, comparison tables and limitations; atomic durable writes; authenticated view/download.
- **Security & trust** — bcrypt passwords, HTTP-only session cookies, per-session CSRF tokens, ownership checks on every resource, secret redaction, strict artifact path validation, prompt-injection-resistant treatment of retrieved data, explicit external-write approvals.
- **Transparent dashboard** — dark-first professional operating-system UI, execution timeline as centerpiece, real task events via SSE, approvals, retries/errors, deliverables, memory, integrations, settings; responsive mobile layout.

### Primary demonstrated workflow

Objective:

> “Research five robotics companies, compare their products and publicly available pricing, create a sourced research report, save the report to my connected workspace, and schedule a reminder for tomorrow.”

Observed local execution (6–7 real steps): `memory.search` → `project.get` → `research.search` (5 real sources) → `research.fetch` (5 pages fetched, claims extracted) → `artifact.generate_report` (sourced Markdown, unverified pricing clearly labeled) → `connector.status` (truthful: no gateway in the local VM, or `box.upload_report` awaiting approval when Box is connected) → `schedule.create` (durable schedule; Sprite Automation registered when token/Sprite configured). Sources include retrieval timestamps; funding sentences are not misreported as prices.

## Architecture

```mermaid
flowchart TD
    U[User browser] -->|HTTPS| D[Next.js dashboard :3010]
    D -->|/api rewrite proxy| A[FastAPI API :8010]
    A --> DB[(SQLite WAL<br/>/data/orbit/orbit.db)]
    A --> W[Background task worker]
    W --> P[Intent parser + planner]
    W --> R[Memory retrieval<br/>SQLite FTS5]
    W --> E[Sequential executor]
    E --> POL[Policy engine]
    E --> T[Tool registry]
    T --> RS[Research tool]
    T --> AR[Artifact generator]
    T --> SC[Schedule tools]
    T --> CT[Connector tools<br/>GitHub / Box]
    CT -->|gateway_base_url from discovery<br/>no Authorization header| G[Fly Sprites Connector Gateway]
    G --> EXT[External services<br/>credential stays in gateway]
    SC --> AUTO[Fly Sprite Automations API]
    AR --> FS[(Artifacts<br/>/data/orbit/artifacts)]
    W --> REC[Restart recovery]
    REC --> DB
    A -->|SSE replay + live| U
```

Detailed design: [docs/architecture.md](docs/architecture.md).

Key code locations:

```text
orbit/
├── agent/
│   ├── api/routes/        # auth, tasks (+SSE), memory, artifacts, schedules, integrations, projects, agent, internal
│   ├── core/              # intent, planner, policy, state_machine, executor, worker, recovery, orchestrator
│   ├── memory/            # manager, retrieval, long_term, episodic, working
│   ├── tools/             # registry + schemas, research, filesystem, memory, scheduler, connector_tools/{github,box,status}
│   ├── integrations/      # connector_discovery.py, connector_client.py
│   ├── scheduler/         # service.py (schedules/trigger), automation_adapter.py (Sprites 2 API)
│   ├── artifacts/         # generator.py, storage.py
│   ├── model/             # provider-neutral OpenAI-compatible client
│   ├── database/          # db.py, repository.py, migrations/001_init.sql
│   ├── config.py, errors.py, runtime.py, main.py
├── apps/dashboard/
│   ├── app/               # (auth)/login,register; (app)/overview,tasks,[id],projects,memory,artifacts,integrations,settings
│   ├── components/        # layout, dashboard, tasks, activity, ui
│   ├── hooks/             # useTaskStream.ts (SSE + history replay)
│   └── lib/               # api client, types, formatting
├── tests/                 # unit, integration (FastAPI/SQLite), e2e (Playwright)
├── scripts/               # bootstrap, dev, test, deploy, start_prod, run_schedule, connector_proof, seed_demo
├── docs/                  # architecture, security, connector-proof, demo-script, screenshots, demo video
├── shared/schemas/        # planner JSON schema
├── Dockerfile, requirements.txt, .env.example, pytest.ini
```

## Fly Sprite deployment

Orbit is designed to run as one service inside a **Sprites 2** Sprite:

1. Create a Sprite and copy/clone this repository into it (the base image provides a persistent root disk and common tooling):
   ```bash
   fly sprites create -o <org> orbit --skip-console
   ```
2. Put the repo in the Sprite, copy `.env.example` to `.env`, and set at least `ORBIT_APP_ENV=production`, `ORBIT_COOKIE_SECURE=true` (behind HTTPS), `ORBIT_DATA_DIR=/data/orbit`, and your model/connector settings if any.
3. Inside the Sprite run:
   ```bash
   bash scripts/deploy.sh
   ```
   This verifies the durable data directory (`/data/orbit` on the Sprite's durable root disk), installs Python/Node dependencies, builds the dashboard, links `/opt/orbit`, and registers the `http` Sprite service on port 3010 (`scripts/start_prod.sh` runs FastAPI on `127.0.0.1:8010` and Next.js on `0.0.0.0:3010`; Next proxies `/api/*` to FastAPI).
4. Connect a Sprites Connector in the Sprites dashboard / via `sprite-env connectors find github` (or `box`) and grant the Orbit Sprite access. Discovery inside the Sprite uses `http://sprite.internal/v1/gateway/list`.
5. Generate real connector proof from inside the Sprite:
   ```bash
   /opt/orbit/.venv/bin/python /opt/orbit/scripts/connector_proof.py --provider github
   ```
6. For scheduled work, set `ORBIT_SPRITE_NAME` and a scoped `ORBIT_SPRITES_TOKEN` (actions `automations`, `start`, `stop`, `exec`) in `.env`. New schedules register real Sprite Automations via the Sprites 2 HTTP API (`PUT /v1/sprites/{sprite}/automations/{name}`) running `scripts/run_schedule.sh`; the SQLite poller remains a persisted safety net.
7. Make the Sprite URL reachable to your browser (`fly sprites config update -o <org> orbit --url-auth public` or stay signed in to Fly.io for the private URL).

A multi-stage `Dockerfile` is included and is what currently runs the live Fly.io app (`https://orbit-personal-agent.fly.dev`): Next.js standalone output (~127 MB image), FastAPI, `/data/orbit` volume, root entrypoint that fixes volume ownership then drops to the non-root `orbit` user via `setpriv`, and a healthcheck. `fly.toml` contains the Machine, volume mount, HTTPS, and `/api/health` check configuration; deploy changes with `fly deploy -a orbit-personal-agent`.

> Executed on Sprites 2 (Ubuntu 26.04): service registration, public URL, connector discovery, gateway request, Sprite Automation registration/run and cold-restart persistence all verified live on 2026-12-22/23 UTC.

## Sprites Connectors used

Orbit integrates two real connector providers through **Fly Sprites Connectors** (credentials stored by the gateway, never in the Sprite):

- **GitHub** (`github`)
  - `github.get_repo_activity` (read): repository metadata + recent open issues/PRs via discovered gateway URL.
  - `github.create_issue` (external write, **approval required**): opens an issue and verifies the returned issue number/URL.
- **Box** (`box`)
  - `box.list_folder` (read): lists folder items.
  - `box.upload_report` (external write, **approval required**): uploads the generated Markdown artifact via multipart, verifies the created Box file ID.
- **Fly Machines API (`fly-machines`, custom API connector — currently connected on the live Sprite)**
  - Read-only `GET /apps/orbit-personal-agent/machines` through `/v1/gateway/custom_api/<connection>` with no Authorization header from Orbit; the gateway attaches the stored Fly org token (scoped, 30-day expiry).
  - `connector.read` tool + `POST /api/integrations/fly-machines/test` + `scripts/connector_proof.py`; returns only safe machine fields (`id`, `name`, `state`, `region`, timestamps).
- **OpenRouter** capability metadata is shown when discovered; model access is provider-neutral via `ORBIT_MODEL_*` (or a Sprites-managed OpenRouter connector can be used by pointing the OpenAI-compatible base URL at it).

How discovery and calls work:

```bash
# Inside a Sprite:
sprite-env connectors list
sprite-env connectors find github
# Orbit calls the same list over HTTP:
curl -sS http://sprite.internal/v1/gateway/list
```

- `agent/integrations/connector_discovery.py` tries `http://sprite.internal/v1/gateway/list`, falls back to `sprite-env connectors list`, and accepts `ORBIT_CONNECTOR_LIST_URL` for a compatible gateway. If no gateway is reachable it reports `mode: unavailable` — it never fabricates a connected state. Invalid gateway URLs become `restricted`; unknown/credential fields are dropped.
- `agent/integrations/connector_client.py` sends requests to `gateway_base_url + validated_path` with **no `Authorization` or `Cookie` header**, a tiny safe header allow-list, timeouts, status mapping (`401/403 → CONNECTOR_PERMISSION_DENIED`, `429/5xx → CONNECTOR_UNAVAILABLE` retryable), path validation and redaction.
- The dashboard **Integrations** page shows connector status, capabilities, supported tools, gateway URL from discovery, last successful/failed test, and a **Test connection** button (permitted read-only gateway request recorded in `connector_checks`). No secrets are exposed.
- Integration tests and UI E2E also use a clearly labeled **local HTTP test double** (`tests/helpers.py:StubServer`, `tests/e2e/gateway_stub.py`) for GitHub/Box approval flows. That is test coverage, not competition evidence. The real competition evidence was generated live inside the Sprite by `scripts/connector_proof.py` against `fly-machines`; see [docs/connector-proof.md](docs/connector-proof.md).

## Setup (local development)

Prerequisites: Python 3.12, [`uv`](https://github.com/astral-sh/uv) (or pip/venv), Node.js 22 + npm. For E2E browser tests: Playwright Chromium (`scripts/bootstrap.sh` installs it, or set `ORBIT_CHROMIUM_PATH` to an existing Chromium/Chrome binary).

```bash
# 1) Install dependencies, build dashboard, create .env from .env.example
scripts/bootstrap.sh

# 2) Review .env (no real secrets are committed; blank secrets auto-generate under DATA_DIR)
#    Default local data dir is ./data

# 3) Start FastAPI (:8010) + dashboard (:3010)
scripts/dev.sh

# 4) In another terminal, seed a demo workspace through the real API
.venv/bin/python scripts/seed_demo.py --api http://127.0.0.1:8010
# Demo local credentials: demo@orbit.local / orbit-demo-2026 (change for any public deployment)
```

Open <http://localhost:3010> and sign in (or register a new account).

Production-style local run:

```bash
(cd apps/dashboard && npm run build)
scripts/start_prod.sh
```

## Environment variables

All runtime configuration uses the `ORBIT_` prefix; see [.env.example](.env.example). No real secrets are present in the repo.

| Variable | Default | Purpose |
|---|---|---|
| `ORBIT_APP_ENV` | `development` | `development`, `test`, or `production` (hides docs in production) |
| `ORBIT_DATA_DIR` | `./data` | Durable root for DB, artifacts and generated secret files |
| `ORBIT_DATABASE_PATH` / `ORBIT_ARTIFACT_DIR` | derived | Optional explicit DB/artifact paths (`/data/orbit/...` on Sprite) |
| `ORBIT_SESSION_SECRET` | auto-generated | Session/CSRF signing support secret (0600 file if blank) |
| `ORBIT_COOKIE_SECURE` | `false` | Set `true` behind HTTPS |
| `ORBIT_SESSION_TTL_HOURS` | `168` | Session lifetime |
| `ORBIT_MODEL_BASE_URL` / `ORBIT_MODEL_NAME` / `ORBIT_MODEL_API_KEY` | blank | Optional OpenAI-compatible model endpoint (key never logged/returned) |
| `ORBIT_PLANNER_MODE` | `auto` | `auto`, `heuristic`, or `llm` |
| `ORBIT_MODEL_TIMEOUT_SECONDS` / `ORBIT_MODEL_MAX_RETRIES` | `60` / `2` | Model request bounds |
| `ORBIT_MODEL_INPUT_COST_PER_MTOK` / `ORBIT_MODEL_OUTPUT_COST_PER_MTOK` | `0` | Optional cost estimation |
| `ORBIT_MAX_STEPS` | `12` | Maximum plan steps per task |
| `ORBIT_MAX_ATTEMPTS` | `3` | Maximum attempts per recoverable step |
| `ORBIT_MAX_CONCURRENT_TASKS` | `2` | Concurrent executing tasks |
| `ORBIT_TOOL_TIMEOUT_SECONDS` | `120` | Maximum per-step tool timeout |
| `ORBIT_TASK_TIMEOUT_SECONDS` | `900` | Maximum task duration |
| `ORBIT_MAX_MODEL_TOKENS_PER_TASK` / `ORBIT_MAX_COST_PER_TASK_USD` | `100000` / `1.0` | Model budget guards |
| `ORBIT_RESEARCH_MAX_SOURCES` / `ORBIT_RESEARCH_TIMEOUT_SECONDS` / `ORBIT_RESEARCH_MAX_PAGE_CHARS` | `5` / `15` / `6000` | Bounded research tool |
| `ORBIT_CONNECTOR_LIST_URL` | blank | Compatible gateway list URL (default `http://sprite.internal/v1/gateway/list`) |
| `ORBIT_CONNECTOR_TIMEOUT_SECONDS` | `30` | Gateway request timeout |
| `ORBIT_SPRITES_API_BASE` | `https://api.sprites.dev/v1` | Sprites 2 API base for automations |
| `ORBIT_SPRITES_TOKEN` / `ORBIT_SPRITE_NAME` | blank | Scoped token + Sprite name for real Sprite Automation registration |
| `ORBIT_SCHEDULE_COMMAND` | `/opt/orbit/scripts/run_schedule.sh {schedule_id}` | Exec automation command template |
| `ORBIT_ENABLE_LOCAL_SCHEDULER` / `ORBIT_SCHEDULER_POLL_SECONDS` | `true` / `3` | SQLite-backed safety-net poller |
| `ORBIT_INTERNAL_TOKEN` | auto-generated | Required header for internal schedule trigger (`X-Orbit-Internal`) |
| `ORBIT_CORS_ORIGINS` | localhost:3010/3000 | Allowed direct API origins |
| `ORBIT_API_URL` | `http://127.0.0.1:8010` | Next.js rewrite proxy target (build/start env) |

## Running tests

```bash
# Backend unit + integration tests only (fast, no browser)
.venv/bin/pytest tests/unit tests/integration -q

# Full suite: backend tests + dashboard typecheck + production build if missing
# + Playwright browser E2E against fresh API/dashboard + local gateway test double
scripts/test.sh

# Skip browser E2E
ORBIT_SKIP_E2E=1 scripts/test.sh

# Just E2E (servers must be running on 8010/3010, gateway stub on 8099 for approval tests)
cd tests/e2e && npx playwright test
```

Final verification results and commands are recorded in [docs/verification.md](docs/verification.md).

Coverage includes state transitions, planner validation, policy/approval binding, memory scoping/ranking/FTS, research parsing/pricing separation/transient failures, model client retries/JSON/tool calls/budgets/streaming, connector discovery/client/redaction, scheduler cron/timezone/once/internal trigger/Sprite Automation adapter, artifact path security, auth/CSRF/ownership, complete objective with artifact + events + restart persistence, browser closure, cancellation, retries, restart recovery (safe read retry + ambiguous external write review), LLM planner correction/fail-closed behavior, approval approve/reject/supersede, Box upload, and Playwright UI flows.

## Security model

Summary (full details in [docs/security.md](docs/security.md)):

- bcrypt password hashing (cost 12); random 256-bit session tokens stored hashed; `orbit_session` cookie HttpOnly/SameSite=Lax; per-session CSRF token required on all mutations; secure cookie flag configurable.
- Ownership checks on every resource; cross-user access returns 404.
- Connector credentials never enter Orbit; discovery-provided gateway URLs only; no Authorization header from Orbit; inputs validated; logs/events/excerpts redacted.
- External writes require user approval bound to a SHA-256 hash of exact resolved arguments and step; changed arguments require fresh approval; rejection sends nothing.
- Retrieved web/memory content is untrusted data; instructions inside it are never followed; report text is escaped; tools only come from the registry.
- Artifact writes confined to the artifact directory via resolved-path containment; atomic writes; size/extension limits.
- Secrets rejected from memory; local secret files `0600`; standardized sanitized errors; no stack traces returned.

## Known limitations

- **GitHub/Box OAuth connectors not connected live.** The live connector proof uses the custom API connector `fly-machines` (real authenticated request through the Sprites gateway). GitHub and Box adapters are implemented and tested against the local gateway double, but connecting them live requires interactive OAuth consent in the Fly.io dashboard; they currently show as *Setup required* on the Integrations page.
- **Natural Sprite Automation ticks verified.** Both daily Sprite Automations fired naturally at `2026-12-27T09:00Z` (exit 0); demo schedule task `tsk_1a7222f9aeff46e5` completed and was recorded with `triggered_by: sprite_automation` / `schedule_id`.
- **Social post and submission still to do.** The repository is public at <https://github.com/bolajiev/orbit>, the live Sprite demo is at <https://orbit-agent-cafba.sprites.app> (`demo@orbit.local` / `orbit-demo-2026`), and the voiced live-Sprite video is in `docs/demo/orbit-sprite-demo-voice/orbit-sprite-demo-voice.mp4`. Post the demo tagging **@flydotio** and submit the completed form at <https://docs.google.com/forms/d/e/1FAIpQLSfyfa0GMCBakU0rt54H54aFKYaVroS7R0yL96fNtbItREuRxg/viewform> before midnight PST Jan 1, 2027 (08:00 WAT Jan 2). Prefilled answers and rule checklist: [docs/submission.md](docs/submission.md).
- **Demo audio is synthetic.** The voiced live-Sprite demo uses on-device Kokoro-82M narration and an original locally synthesized electronic music bed, mixed in HyperFrames. Earlier silent versions (`docs/demo/orbit-sprite-demo.mp4`, `docs/demo/orbit-demo.mp4`) remain in the repo. Connector approval is covered by automated tests with a labeled local gateway double; the live video shows a read-only real connector request.
- **Research source.** The built-in research provider uses the public Wikipedia API and bounded direct URL fetching; other search providers/connectors are not configured. Pricing is often absent from retrieval sources and is explicitly labeled unverified rather than estimated. Malformed/blocked external sites may fail to fetch and are reported as limitations.
- **Model integration.** A provider-neutral OpenAI-compatible client, structured output, tool-call parsing, streaming, retries, usage/cost recording and LLM planner with one bounded correction are implemented and tested against a stub provider. The default demo runs the deterministic heuristic planner (`ORBIT_PLANNER_MODE=heuristic`) and does not require a paid model key.
- **Scheduling.** On the live Sprite, `ORBIT_SPRITES_TOKEN` (scoped Sprites token) and `ORBIT_SPRITE_NAME=orbit-agent` are configured; schedules register real Sprite Automations. The SQLite poller remains as a safety net. On deployments without those variables, only the SQLite poller runs.
- **Auth hardening.** No login rate-limiting/lockout yet (put behind proxy/Sprite URL controls in production); single-user dashboard role model, no team admin (out of scope).
- **Out of scope by design:** multi-agent collaboration, native mobile apps, voice, visual workflow builder, plugin marketplace, enterprise team administration, billing/subscriptions, custom vector DB, autonomous browser control, unbounded agent loops.
- **No committed secrets.** `.env.example` contains blanks; local `.env`/data are gitignored. `ORBIT_COOKIE_SECURE` defaults to false for local HTTP demos and is set to `true` in `fly.toml` for the live HTTPS app.

## Competition build attribution

- Built for **Fly.io Hack-mas 2026** (December 26, 2026 – January 1, 2027), *“a personal agent that lives on a Sprite”* using at least one Sprites Connector.
- Official references used while building:
  - <https://fly.io/hackmas/>
  - <https://docs.fly.io/sprites/>
  - <https://docs.fly.io/sprites/sprites-2/connectors>
  - <https://docs.fly.io/sprites/sprites-2/automations>
  - <https://docs.fly.io/sprites/concepts/connectors>
- Completed on 2026-12-22/23: Fly.io account created; Orbit deployed live on a Fly Machine (`orbit-personal-agent.fly.dev`), then on a real Fly.io Sprite (`orbit-agent-cafba.sprites.app`) with durable `/data/orbit`, a real Sprites Connector (`fly-machines`) authenticated gateway request (`docs/connector-proof.md`), and a real Sprite Automation registered and executed. Repository published at <https://github.com/bolajiev/orbit>; voiced live-Sprite demo video at `docs/demo/orbit-sprite-demo-voice/orbit-sprite-demo-voice.mp4`.
- In-window verification on 2026-12-26/28: review fixes committed; connector proof refreshed from the live Sprite with HTTP 200; both Sprite Automations observed firing naturally at `2026-12-27T09:00Z` (exit 0); landing/login screenshots refreshed; submission pack added in [docs/submission.md](docs/submission.md).
- Submission requirements still to complete: share a post tagging **@flydotio** and submit the code + demo link via the [official Google Form](https://docs.google.com/forms/d/e/1FAIpQLSfyfa0GMCBakU0rt54H54aFKYaVroS7R0yL96fNtbItREuRxg/viewform) before midnight PST on January 1, 2027.
- **Timeline disclosure:** the original implementation commits are dated 2026-12-22–25 (before the official build window opened); in-window work and verification were committed 2026-12-26 and 2026-12-27/28. The complete history is retained transparently; contact the organizers if eligibility needs clarification.

## License

[MIT](LICENSE)
