# Verification Log

Environment: plain Linux VM (no Fly.io account, no Sprites runtime, `sprite.internal` not resolvable), Python 3.12.3, Node.js 22.23.5, SQLite (WAL), Chromium via Playwright. Date on environment clock: 2026-12-22.

## Automated test run — `./scripts/test.sh`

Command:

```bash
./scripts/test.sh
```

Result (captured in `/tmp/orbit-final-test.log`, summarized here):

| Stage | Result |
|---|---|
| Backend unit + integration (`pytest tests/unit tests/integration -q`) | **47 passed** in 87.89s |
| Dashboard `tsc --noEmit` | **passed** (0 errors) |
| Dashboard production build (`next build`) | **passed** (Next.js 16.5.3, 13 routes) |
| Playwright E2E (`npx playwright test`, 10 tests, real API + Next + local gateway test double) | **10 passed** (4.3m) |

The E2E run starts a fresh SQLite data directory in `/tmp`, a local HTTP gateway double on `127.0.0.1:8099` **for connector-adapter UI tests only**, FastAPI on `127.0.0.1:8010`, and the production Next.js build on `127.0.0.1:3010`. It cleans up all processes on exit.

### Backend tests (47)

- **Unit (28):** task/step state transitions and invalid-transition enforcement; atomic claim/cancel; planner schema/tool/arg/dependency/risk normalization; policy destructive/unknown/argument/approval-binding/budget checks; heuristic plans for research/reminder/memory/GitHub/Box/fallback connector; memory retrieval scoping/ranking/FTS/secret rejection; research claim/pricing extraction and transient vs 404 fetch behavior; model client structured output fallback, retries, timeout, invalid JSON, tool-call parsing, budget guard, streaming, cost/token usage; connector discovery parsing/redaction/unavailable truthfulness; connector client path safety; scheduler cron/timezone/once validation, SQLite trigger/dedupe/poller, Sprite Automation adapter PUT/PATCH/DELETE and error redaction.
- **Integration (19):** auth/cookies/CSRF/logout/error shapes; ownership isolation across users; complete objective with ≥3 steps, artifact, events, SSE + Last-Event-ID replay, activity, agent status, episodic memory, memory persistence and login after full app restart; browser-closure independence; cancellation stops future steps and marks in-flight cancelled; safe read recovery retries without repeating completed steps; ambiguous in-flight external write recovery pauses for review, approves once, rejects without write; GitHub read through gateway URL with no auth headers and event capture; external GitHub issue approval binding, argument-change supersede, approve/reject; Box upload multipart approval and verified file ID; integration status/test read-only calls and last-check recording; LLM planner success/correction/fail-closed; transient retry then success; bounded retry exhaustion; non-retryable error no retry; schedule CRUD/validation/local scheduler fires once; internal trigger auth/dedupe/disabled; LLM usage/cost recording.

### Browser E2E tests (10)

1. `approval.spec.ts` — connected gateway providers, test connection via gateway, truthful OpenRouter “Setup required” state.
2. `approval.spec.ts` — external GitHub write pauses for approval; approve executes exactly once; reject sends no write and fails `APPROVAL_REJECTED`.
3. `auth.spec.ts` — unauthenticated visitors redirect to login.
4. `auth.spec.ts` — register through UI, reload session, sign out, wrong password error, sign in again.
5. `auth.spec.ts` — all 7 primary navigation screens render for a new workspace.
6. `closure.spec.ts` — submit task, close browser context, wait, reopen fresh context, see persisted completed task/timeline/deliverable.
7. `memory_projects.spec.ts` — create memory in UI, search, new browser context still sees memory, delete with confirmation.
8. `memory_projects.spec.ts` — create project in UI, task appears, search/filter empty state and clear filters.
9. `responsive.spec.ts` — 390×844 mobile navigation drawer and no horizontal overflow on overview/memory/tasks.
10. `workflow.spec.ts` — complete research objective with real Wikipedia research, live SSE timeline, plan, generated report opened in viewer (Executive Summary, Comparison, Sources, retrieval timestamps), scheduled follow-up, Deliverables page, Memory episodic entry, Tasks list.

Final run exit code: **0** (`/tmp/orbit-final-test.log`).

## Real workflow evidence observed

- Two real objectives ran during the recorded demo **without** any connector gateway: the six-step research/plan/report/schedule workflow completed with 5 real Wikipedia sources fetched, a sourced Markdown report (around 10 KB) with inline `[1]…[5]` citations and explicit “no public pricing figures were found / not verified” labeling, a durable schedule for tomorrow 09:00 UTC, an episodic memory, and a truthful `connector.status` → `mode: unavailable` step.
- Source titles in the recorded run: Neura Robotics, Universal Robots, Mantis Robotics, X Square Robot, PickNik Robotics. Funding/acquisition sentences were not reported as prices; pricing absent from those sources was labeled unverified.
- Demo video: `docs/demo/orbit-demo.mp4` — 87.24s, H.264, 1440×900, 1.3 MB. Recorded from the real local runtime: sign in → submit objective → live timeline → report viewer → Deliverables → Memory → Integrations (truthful unavailable banner) → reopen in a new session.
- Screenshots in `docs/screenshots/`: login, overview, tasks, task-detail, report-preview, memory, deliverables, projects, integrations, settings, mobile-overview, mobile-task.

## Competition release gates (truthful status)

| Gate | Status |
|---|---|
| Agent runs on a real Fly.io Sprite | ❌ **Not done in this environment** — no Fly.io account/Sprite. Deployment script prepared (`scripts/deploy.sh`), not executed. |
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

The primary outstanding requirement is executing on a real Fly.io Sprite with a connected Sprites Connector, generating real `docs/connector-proof.md` evidence via `scripts/connector_proof.py`, and completing the official submission steps. Nothing in this repository fakes that proof.
