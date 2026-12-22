# Verification Log

Environment: plain Linux VM (no Sprites runtime, `sprite.internal` not resolvable), Python 3.12.3, Node.js 22.23.5, SQLite (WAL), Chromium via Playwright. Date on environment clock: 2026-12-22. A Fly.io account was created during the session and the first Orbit app was deployed to Fly.io Machines (`orbit-personal-agent.fly.dev`, region `fra`).

## Automated test run — `./scripts/test.sh`

Command:

```bash
./scripts/test.sh
```

Result (captured in `/tmp/orbit-final-test.log`, summarized here):

| Stage | Result |
|---|---|
| Backend unit + integration (`pytest tests/unit tests/integration -q`) | **47 passed** in 64.36s |
| Dashboard `tsc --noEmit` | **passed** (0 errors) |
| Dashboard production build (`next build`) | **passed** (Next.js 16.5.3, 13 routes) |
| Playwright E2E (`npx playwright test`, 11 tests, real API + Next + local gateway test double) | **11 passed** (3.3m) |

The E2E run starts a fresh SQLite data directory in `/tmp`, a local HTTP gateway double on `127.0.0.1:8099` **for connector-adapter UI tests only**, FastAPI on `127.0.0.1:8010`, and the production Next.js build on `127.0.0.1:3010`. It cleans up all processes on exit.

### Backend tests (47)

- **Unit (28):** task/step state transitions and invalid-transition enforcement; atomic claim/cancel; planner schema/tool/arg/dependency/risk normalization; policy destructive/unknown/argument/approval-binding/budget checks; heuristic plans for research/reminder/memory/GitHub/Box/fallback connector; memory retrieval scoping/ranking/FTS/secret rejection; research claim/pricing extraction and transient vs 404 fetch behavior; model client structured output fallback, retries, timeout, invalid JSON, tool-call parsing, budget guard, streaming, cost/token usage; connector discovery parsing/redaction/unavailable truthfulness; connector client path safety; scheduler cron/timezone/once validation, SQLite trigger/dedupe/poller, Sprite Automation adapter PUT/PATCH/DELETE and error redaction.
- **Integration (19):** auth/cookies/CSRF/logout/error shapes; ownership isolation across users; complete objective with ≥3 steps, artifact, events, SSE + Last-Event-ID replay, activity, agent status, episodic memory, memory persistence and login after full app restart; browser-closure independence; cancellation stops future steps and marks in-flight cancelled; safe read recovery retries without repeating completed steps; ambiguous in-flight external write recovery pauses for review, approves once, rejects without write; GitHub read through gateway URL with no auth headers and event capture; external GitHub issue approval binding, argument-change supersede, approve/reject; Box upload multipart approval and verified file ID; integration status/test read-only calls and last-check recording; LLM planner success/correction/fail-closed; transient retry then success; bounded retry exhaustion; non-retryable error no retry; schedule CRUD/validation/local scheduler fires once; internal trigger auth/dedupe/disabled; LLM usage/cost recording.

### Browser E2E tests (11)

1. `approval.spec.ts` — connected gateway providers, test connection via gateway, truthful OpenRouter “Setup required” state.
2. `approval.spec.ts` — external GitHub write pauses for approval; approve executes exactly once; reject sends no write and fails `APPROVAL_REJECTED`.
3. `auth.spec.ts` — landing page (“Close it. It keeps running.”) explains the product, has no horizontal overflow, and routes into registration with the redesigned auth screen.
4. `auth.spec.ts` — unauthenticated visitors redirect to login.
5. `auth.spec.ts` — register through UI, reload session, sign out, wrong password error, sign in again.
6. `auth.spec.ts` — all 7 primary navigation screens render for a new workspace.
7. `closure.spec.ts` — submit task, close browser context, wait, reopen fresh context, see persisted completed task/timeline/deliverable.
8. `memory_projects.spec.ts` — create memory in UI, search, new browser context still sees memory, delete with confirmation.
9. `memory_projects.spec.ts` — create project in UI, task appears, search/filter empty state and clear filters.
10. `responsive.spec.ts` — 390×844 mobile landing + navigation drawer, no horizontal overflow on landing/overview/memory/tasks.
11. `workflow.spec.ts` — complete research objective with real Wikipedia research, live SSE timeline, plan, generated report opened in viewer (Executive Summary, Comparison, Sources, retrieval timestamps), scheduled follow-up, Deliverables page, Memory episodic entry, Tasks list.

Final run exit code: **0** (`/tmp/orbit-industrial-test.log`): 47 backend tests + 11 Playwright E2E tests passed after the final industrial landing/auth/dashboard redesign.

## Real workflow evidence observed

- Two real objectives ran during the recorded demo **without** any connector gateway: the six-step research/plan/report/schedule workflow completed with 5 real Wikipedia sources fetched, a sourced Markdown report (around 10 KB) with inline `[1]…[5]` citations and explicit “no public pricing figures were found / not verified” labeling, a durable schedule for tomorrow 09:00 UTC, an episodic memory, and a truthful `connector.status` → `mode: unavailable` step.
- Source titles in the recorded run: Neura Robotics, Universal Robots, Mantis Robotics, X Square Robot, PickNik Robotics. Funding/acquisition sentences were not reported as prices; pricing absent from those sources was labeled unverified.
- Demo video: `docs/demo/orbit-demo.mp4` — 81.72s, H.264, 1440×900, 1.7 MB. Recorded from the real local runtime: landing page → sign in → submit objective → live timeline → report viewer → Deliverables → Memory → Integrations (truthful unavailable banner) → reopen in a new session.
- Screenshots in `docs/screenshots/`: login, overview, tasks, task-detail, report-preview, memory, deliverables, projects, integrations, settings, mobile-overview, mobile-task.

## Fly.io live deployment verification (first app on Machines)

- Signup/login: `fly auth login --code ...` → `fly auth whoami` = `johnvictor88007773@gmail.com`; org `Johnn` (`personal`).
- Launch: `fly launch --no-deploy --org personal --region fra --no-db --no-redis --no-object-storage --yes --name orbit-personal-agent --dockerfile Dockerfile --internal-port 3010 --auto-stop stop` → app created, `fly.toml` written and valid.
- Volume + secrets: `fly volumes create orbit --region fra --size 1 --yes`; `fly secrets set --stage ORBIT_SESSION_SECRET=... ORBIT_INTERNAL_TOKEN=...` (generated, not committed).
- Deploy: `fly deploy -a orbit-personal-agent` → **exit 0**, image size **127 MB**, machine `9080e60eead578` created in `fra`.
- `fly status`: app `orbit-personal-agent`, hostname `orbit-personal-agent.fly.dev`, machine started; `fly checks list`: `servicecheck-00-http-3010` **passing** (`{"status":"ok","version":"1.0.0",...}`).
- Public checks: `GET https://orbit-personal-agent.fly.dev/api/health` → **200**; `/login` → **200** and headless Chromium rendered “Welcome back”.
- Live workflow smoke test: registered account, created project + memory + task, task completed with 3 steps, generated and downloaded a 1,267-byte Markdown artifact.
- Persistence: restarted machine (`fly machines restart 9080e60eead578 -a orbit-personal-agent`), health check passed again; login succeeded and task, artifact download, and episodic memory all persisted on the mounted volume `/data/orbit`.

## Competition release gates (truthful status)

| Gate | Status |
|---|---|
| Fly.io account + first app deployed on Machines | ✅ Live at <https://orbit-personal-agent.fly.dev> (regular Fly Machine, not a Sprite) |
| Agent runs on a real Fly.io Sprite | ❌ **Not done yet** — Fly.io account exists now, but no Sprite was created/run. Deployment script prepared (`scripts/deploy.sh`), not executed on a Sprite. |
| At least one real Sprites Connector is used | ⚠️ Adapter implemented + tested against local HTTP double; ❌ real connected request not executed here. |
| Connector proof documented | ⚠️ `docs/connector-proof.md` documents honest non-executed status, local adapter verification and exact in-Sprite proof procedure (`scripts/connector_proof.py`). Real proof still to run. |
| Multi-step task execution works | ✅ Backend + E2E + video (6–7 steps). |
| Task state survives process restart | ✅ Integration tests (safe recovery + persistence across app recreation). |
| Browser closure does not terminate agent task | ✅ Integration test + Playwright closure test + video. |
| Memory works across sessions | ✅ Integration restart test + Playwright cross-context memory test. |
| Real task events appear in dashboard | ✅ SSE + history + Playwright assertions + video. |
| Approval flow works | ✅ Backend + Playwright UI against local gateway double; real-connected-service approval still to verify on Sprite. |
| Artifact can be opened or downloaded | ✅ Authenticated download + Markdown viewer + Playwright + screenshots. |
| No secrets are committed or exposed | ✅ No real secrets; `.env`/data/secret files gitignored; test fixtures contain obvious dummy strings only. |
| Demo is repeatable | ✅ `scripts/dev.sh`, `scripts/seed_demo.py`, `tests/e2e/make-demo-media.mjs`, `docs/demo-script.md`, `docs/demo/orbit-demo.mp4`. |
| Published repository, social post, submission | ❌ Requires team accounts and is outside this environment. |

## Known verification gap

The primary outstanding requirement is executing on a real Fly.io Sprite with a connected Sprites Connector, generating real `docs/connector-proof.md` evidence via `scripts/connector_proof.py`, and completing the official submission steps. The live Fly.io Machine app demonstrates the deployed stack and durable volume persistence; it does not substitute for the Sprite/Connector competition requirement. Nothing in this repository fakes that proof.
