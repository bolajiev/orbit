# Verification Log

Environment: plain Linux VM (no Sprites runtime, `sprite.internal` not resolvable), Python 3.12.3, Node.js 22.23.5, SQLite (WAL), Chromium via Playwright. Initial deployment date: 2026-12-22. A Fly.io account was created during the session; Orbit is deployed on a Fly.io Sprite (`orbit-agent-cafba.sprites.app`) and a Fly.io Machine (`orbit-personal-agent.fly.dev`, region `fra`). Latest review-fix verification: 2026-12-26.

## Automated test run — `./scripts/test.sh`

Command:

```bash
./scripts/test.sh
```

Result after post-review fixes (captured in `/tmp/orbit-fixes-test.log`, summarized here):

| Stage | Result |
|---|---|
| Backend unit + integration (`pytest tests/unit tests/integration -q`) | **57 passed** in 76.34s |
| Dashboard `tsc --noEmit` | **passed** (0 errors) |
| Dashboard production build (`next build`) | **passed** (Next.js 16.5.3, 13 routes) |
| Playwright E2E (`npx playwright test`, 13 tests, real API + Next + local gateway test double) | **13 passed** (2.9m) |

The E2E run starts a fresh SQLite data directory in `/tmp`, a local HTTP gateway double on `127.0.0.1:8099` **for connector-adapter UI tests only**, FastAPI on `127.0.0.1:8010`, and the production Next.js build on `127.0.0.1:3010`. It cleans up all processes on exit.

### Backend tests (57)

- **Unit (33):** task/step state transitions and invalid-transition enforcement; atomic claim/cancel; planner schema/tool/arg/dependency/risk normalization; policy destructive/unknown/argument/approval-binding/budget checks; heuristic plans for research/reminder/memory/GitHub/Box/fallback connector; memory retrieval scoping/ranking/FTS/secret rejection; research claim/pricing extraction and transient vs 404 fetch behavior; model client structured output fallback, retries, timeout, invalid JSON, tool-call parsing, budget guard, streaming, cost/token usage; connector discovery parsing/redaction/unavailable truthfulness; connector client path safety; scheduler cron/timezone/once validation, SQLite trigger/dedupe/poller, Sprite Automation adapter PUT/PATCH/DELETE and error redaction.
- **Integration (24):** auth/cookies/CSRF/logout/error shapes; ownership isolation across users; complete objective with ≥3 steps, artifact, events, SSE + Last-Event-ID replay, activity, agent status, episodic memory, memory persistence and login after full app restart; browser-closure independence; cancellation stops future steps and marks in-flight cancelled; safe read recovery retries without repeating completed steps; ambiguous in-flight external write recovery pauses for review, approves once, rejects without write; GitHub read through gateway URL with no auth headers and event capture; external GitHub issue approval binding, argument-change supersede, approve/reject; Box upload multipart approval and verified file ID; integration status/test read-only calls and last-check recording; LLM planner success/correction/fail-closed; transient retry then success; bounded retry exhaustion; non-retryable error no retry; schedule CRUD/validation/local scheduler fires once; internal trigger auth/dedupe/disabled; LLM usage/cost recording; custom API connector discovery normalization, read-only test endpoint and `connector.read` task with safe response summarization; 72-UTF-8-byte password rejection at registration with 72-byte boundary acceptance; blank/whitespace project name rejection on create and patch with trimming; research relevance filtering/requested-count enforcement and acronym-preserving report titles; reminder/memory command narrowing, client-timezone reminder creation, schedule run-now ownership/immutability and retry-limit alignment.

### Second review pass fixes verified (2026-12-29)

Fixed the findings from the second end-to-end in-app review:

- **Explicit reminder/memory commands are narrow:** `Remind me to review the research report…` plans only `memory.search → schedule.create` (no Wikipedia/report), and `Remember that … reports … pricing` plans only `memory.search → memory.save` (no report artifact). Both still save/schedule correctly.
- **Client timezone handling:** `POST /api/tasks` accepts and persists an IANA `timezone` (migration `002_task_timezone.sql`), `ObjectiveComposer` sends the browser timezone, and reminder time parsing computes local “tomorrow at 9am” in that zone. Live check: `America/Los_Angeles` → `2026-12-29T17:00:00Z`, with schedule `timezone=America/Los_Angeles`.
- **Schedule timezone display:** Overview and task detail format schedule times with the schedule’s own `timeZone` and label it accordingly (no more PST time labelled UTC).
- **Schedule management UI:** Overview schedule cards now have **Run now**, **Pause/Resume**, **Edit** (name, cron/ISO expression, timezone, objective) and **Delete** with confirmation, backed by authenticated `POST /api/schedules/{id}/run` + existing PATCH/DELETE routes. Paused schedules remain visible; run-now creates a task without moving `next_run_at`.
- **Failed planning copy:** failed tasks with zero steps now say “No approvals were requested — this task failed before any steps could run.” instead of claiming only read/local tools ran.
- **Retry-limit consistency:** heuristic plan steps use the configured `max_attempts` (default 3) for read/local steps, 1 for `schedule.create`/external writes, matching Settings.
- **Project selector cache:** Projects create/delete calls `router.refresh()` and Overview refreshes on focus/visibility.
- **Cleanup:** removed the reviewer’s two leftover active reminders from `orbit.tester.2026@example.com`.
- **Verification:** 57 backend tests (33 unit + 24 integration) and 13 Playwright E2E tests pass; all fixed live on `https://orbit-agent-cafba.sprites.app` (including pause/edit/run-now/delete and memory-only/reminder checks).

### Post-review fixes verified (2026-12-26)

All findings from the end-to-end review were fixed with regression coverage and deployed live:

- **Registration >72 UTF-8 byte passwords:** `RegisterRequest` and `LoginRequest` now reject passwords over bcrypt's 72-byte limit with HTTP 422 `VALIDATION_ERROR`; defensive guard added in `hash_password`. Live Sprite repro `é × 72` returned 422 (was 500); 72-byte ASCII and 36×`é` registrations return 201.
- **Blank project names:** `ProjectCreate`/`ProjectUpdate` strip and require non-blank names (and reject explicit `null`); route also trims descriptions. Live Sprite `POST /api/projects {"name":" "}` and `PATCH {"name":"   "}` both returned 422; `"  UI QA Alpha  "` stored as `"UI QA Alpha"`.
- **Clock-skew timestamps:** `relativeTime` clamps small future deltas (≤120s) to `just now`, verified with Node checks (`+37s` → `just now`, `+90s` → `just now`, `+180s` → `2m from now`).
- **Landing/login deployment copy:** source now says Fly.io Sprite, `/ fra · fly.io sprite`, `orbit-agent-cafba.sprites.app`, and “Continues on the Fly.io Sprite…”. Verified in live Sprite HTML (`/` and `/login`).
- **Research count/relevance/title casing:** heuristic planner now reads requested item counts (e.g. “three robotics companies” → search `max_results=3`, fetch `max_pages=3`); research search requests extra Wikipedia candidates, prefers descriptive lowercase topic matches over brand names containing the term, and the report generator caps sources to the requested count; report titles preserve/canonicalize acronyms (`UI`, `QA`, `MVP`, `API`). Live demo task `tsk_9896a7501dbd4ab6` produced 3 relevant sources (`Neura Robotics`, `Universal Robots`, `Mantis Robotics`), 9,133 bytes, no `SharkNinja`/`X Square Robot`/`USRobotics`; live status report title `# Project Status UI QA Report`.

Final local verification after fixes: **54 backend tests passed** (31 unit + 23 integration), dashboard typecheck + production build passed, **11 Playwright E2E passed**.

### Browser E2E tests (13)

1. `approval.spec.ts` — connected gateway providers, test connection via gateway, truthful OpenRouter “Setup required” state.
2. `approval.spec.ts` — external GitHub write pauses for approval; approve executes exactly once; reject sends no write and fails `APPROVAL_REJECTED`.
3. `auth.spec.ts` — landing page (“Close it. It keeps running.”) explains the product, shows the live Fly.io Sprite deployment copy, has no horizontal overflow, and routes into registration with the redesigned auth screen.
4. `auth.spec.ts` — unauthenticated visitors redirect to login.
5. `auth.spec.ts` — register through UI, reload session, sign out, wrong password error, sign in again.
6. `auth.spec.ts` — all 7 primary navigation screens render for a new workspace.
7. `closure.spec.ts` — submit task, close browser context, wait, reopen fresh context, see persisted completed task/timeline/deliverable.
8. `memory_projects.spec.ts` — create memory in UI, search, new browser context still sees memory, delete with confirmation.
9. `memory_projects.spec.ts` — create project in UI, task appears, search/filter empty state and clear filters.
10. `responsive.spec.ts` — 390×844 mobile landing + navigation drawer, no horizontal overflow on landing/overview/memory/tasks.
11. `workflow.spec.ts` — complete research objective with real Wikipedia research, live SSE timeline, plan, generated report opened in viewer (Executive Summary, Comparison, Sources, retrieval timestamps), scheduled follow-up, Deliverables page, Memory episodic entry, Tasks list.

Final run exit code: **0** (`/tmp/orbit-sprite-final-test.log`): 48 backend tests + 11 Playwright E2E tests passed after the Sprite deployment, real connector tooling and final industrial UI.

## Real workflow evidence observed

- Two real objectives ran during the recorded demo **without** any connector gateway: the six-step research/plan/report/schedule workflow completed with 5 real Wikipedia sources fetched, a sourced Markdown report (around 10 KB) with inline `[1]…[5]` citations and explicit “no public pricing figures were found / not verified” labeling, a durable schedule for tomorrow 09:00 UTC, an episodic memory, and a truthful `connector.status` → `mode: unavailable` step.
- Source titles in the recorded run: Neura Robotics, Universal Robots, Mantis Robotics, X Square Robot, PickNik Robotics. Funding/acquisition sentences were not reported as prices; pricing absent from those sources was labeled unverified.
- Local demo video: `docs/demo/orbit-demo.mp4` — 81.72s, H.264, 1440×900, 1.7 MB. Recorded from the real local runtime: landing page → sign in → submit objective → live timeline → report viewer → Deliverables → Memory → Integrations (truthful unavailable banner) → reopen in a new session.
- Live-Sprite demo video: `docs/demo/orbit-sprite-demo.mp4` — 123.36s, H.264, 1440×900, on-screen captions (no audio). Recorded 2026-12-23 UTC against the live Sprite and seeded `demo@orbit.local` account (`scripts/seed_demo.py` + API): real connector test HTTP 200, completed connector task `tsk_1986a865e17c4c92` (`memory.search → project.get → connector.read`), live research task `tsk_351f9dc6506a4392` (5 steps, 5 sources, 10,537-byte report), Deliverables, and registered Sprite Automation `orbit-sch_093668d529824003`.
- Voiced live-Sprite demo video: `docs/demo/orbit-sprite-demo-voice/orbit-sprite-demo-voice.mp4` — 120.17s, 7.8 MB, H.264 + AAC 48 kHz stereo, 1440×900, 25 fps, −16.3 LUFS / −1.5 dBTP. HyperFrames project trims the 3.2 s blank page-load prefix, adds 18 on-device Kokoro-82M narration lines (`af_heart`) and an original locally synthesized electronic music bed; `hyperframes check` returned 0 errors / 0 warnings across lint, runtime, layout, motion, contrast, craft and audio.
- Screenshots in `docs/screenshots/`: login, overview, tasks, task-detail, report-preview, memory, deliverables, projects, integrations, settings, mobile-overview, mobile-task.

## Fly.io live deployment verification (first app on Machines)

- Official Fly.io account: `jimohvictor2007@gmail.com` is the sole admin/member of shared org `johnn-562` (verified 2026-12-28). It has access to the app, Sprite, `fly-machines` connector, tokens and both Sprite Automations. The original setup account was removed from the organization, its connector token was revoked, its Sprite tokens were revoked, and the updated connector/Sprite credentials now belong to the official account.
- Launch: `fly launch --no-deploy --org personal --region fra --no-db --no-redis --no-object-storage --yes --name orbit-personal-agent --dockerfile Dockerfile --internal-port 3010 --auto-stop stop` → app created, `fly.toml` written and valid.
- Volume + secrets: `fly volumes create orbit --region fra --size 1 --yes`; `fly secrets set --stage ORBIT_SESSION_SECRET=... ORBIT_INTERNAL_TOKEN=...` (generated, not committed).
- Deploy: `fly deploy -a orbit-personal-agent` → **exit 0**, image size **127 MB**, machine `9080e60eead578` created in `fra`.
- `fly status`: app `orbit-personal-agent`, hostname `orbit-personal-agent.fly.dev`, machine started; `fly checks list`: `servicecheck-00-http-3010` **passing** (`{"status":"ok","version":"1.0.0",...}`).
- Public checks: `GET https://orbit-personal-agent.fly.dev/api/health` → **200**; `/login` → **200** and headless Chromium rendered “Welcome back”.
- Live workflow smoke test: registered account, created project + memory + task, task completed with 3 steps, generated and downloaded a 1,267-byte Markdown artifact.
- Persistence: restarted machine (`fly machines restart 9080e60eead578 -a orbit-personal-agent`), health check passed again; login succeeded and task, artifact download, and episodic memory all persisted on the mounted volume `/data/orbit`.

## Fly.io Sprite live verification (competition runtime)

- **Sprite:** `orbit-agent` in shared org `johnn-562`; public URL <https://orbit-agent-cafba.sprites.app>; Ubuntu 26.04, Python 3.14.8, Node v26.10.0.
- **Deploy:** repository pushed as tar + extracted to `/home/sprite/orbit`; `scripts/deploy.sh` ran inside the Sprite: created durable `/data/orbit`, installed Python/Node deps, built Next.js standalone, linked `/opt/orbit`, registered service `http` (`/home/sprite/orbit/scripts/start_prod.sh`, port 3010, restart always). Public URL auth enabled with `fly sprites config update orbit-agent --url-auth public`. Fixed `deploy.sh` to copy `.next/static` and `public` into the standalone bundle; verified CSS/JS assets return HTTP 200 externally and headless Chromium renders the new industrial UI.
- **Live smoke test:** registered user via public API, created project/memory/task, completed 3 steps, downloaded 1283-byte Markdown artifact. Cold restart (`fly sprites stop --cold --force --yes` then `fly sprites start --cold`) → health 200, login OK, old task/artifact/memory/schedule/connector all persisted on `/data/orbit`.
- **Real Sprites Connector:** discovery inside Sprite returned `sprites_gateway`, 1 connection + 137 available providers. Created least-privilege custom API connector `fly-machines` (connection `IdRdhCs1HwVM7h6WM7o50Q`, provider `custom_api`, base `https://api.machines.dev/v1`, test URL `.../apps/orbit-personal-agent/machines`, policy `name_prefix=orbit-agent`, `allowed_endpoints=["/apps/orbit-personal-agent/machines"]`, credential = 30-day org token stored encrypted by gateway).
  - Real proof script inside Sprite: `.venv/bin/python scripts/connector_proof.py --provider fly-machines` → `HTTP 200`, 212 ms, real machine list JSON; wrote `docs/connector-proof.md`.
  - Live `POST /api/integrations/fly-machines/test` → HTTP 200 (`custom api items=1`, upstream 200) recorded in `connector_checks`.
  - Live task `tsk_71c0ee383392497c`: “Query the connected fly-machines service through the Sprites connector and list its machines.” → steps `memory.search`, `connector.read` completed; upstream HTTP 200; only safe machine fields returned; tool event captures connector/upstream_status; screenshots `docs/screenshots/sprite-integrations.png` and `sprite-connector-task.png`.
- **Real Sprite Automation:** created schedule `sch_0f78898892ca4fe9` (`0 9 * * *`, UTC) via API; response `automation_status: registered`, `automation_name: orbit-sch_0f78898892ca4fe9`. `fly sprites automations list` shows exec action `/bin/sh -c '/opt/orbit/scripts/run_schedule.sh sch_0f78898892ca4fe9'`, enabled. Ran `fly sprites automations run` → exit 0; internal trigger created task `tsk_ec36bb2edfc643f6` (`triggered_by: sprite_automation`, `schedule_id` in `task.created`), completed with deliverable. Natural ticks fired on `2026-12-27T09:00:01–02Z` for both automations (exit 0); demo schedule `sch_093668d529824003` created task `tsk_1a7222f9aeff46e5` (`schedule_id` in `task.created`), completed with a deliverable. Automation + schedule persisted after cold restart.
- **Remaining live-dev gaps:** GitHub/Box OAuth connectors still show Setup required (require interactive OAuth consent; adapters tested against local gateway double). Sprite Automation was verified via platform run-now (same exec path); the natural 09:00 UTC tick was ~10 hours away at verification time. No real external write (GitHub issue/Box upload) was executed live; approval binding/execution/rejection is tested against the local gateway double.

## Competition release gates (truthful status)

| Gate | Status |
|---|---|
| Fly.io account + first app deployed on Machines | ✅ Live at <https://orbit-personal-agent.fly.dev> |
| Agent runs on a real Fly.io Sprite | ✅ Live at <https://orbit-agent-cafba.sprites.app>; service `http` port 3010; cold-restart persistence verified |
| At least one real Sprites Connector is used | ✅ Connected `fly-machines` custom API connector via Sprite gateway; authenticated real request HTTP 200 (proof script, integration test endpoint, and `connector.read` task) |
| Connector proof documented | ✅ `docs/connector-proof.md` generated from a real in-Sprite request (redacted), plus screenshots and live test/task evidence |
| Multi-step task execution works | ✅ Backend + E2E + video (6–7 steps). |
| Task state survives process restart | ✅ Integration tests (safe recovery + persistence across app recreation). |
| Browser closure does not terminate agent task | ✅ Integration test + Playwright closure test + video. |
| Memory works across sessions | ✅ Integration restart test + Playwright cross-context memory test. |
| Real task events appear in dashboard | ✅ SSE + history + Playwright assertions + video. |
| Approval flow works | ✅ Backend + Playwright UI tests with local gateway double (approve/reject/supersede); real live connector proof used read-only custom API (no real external write executed live). |
| Artifact can be opened or downloaded | ✅ Authenticated download + Markdown viewer + Playwright + screenshots. |
| No secrets are committed or exposed | ✅ No real secrets; `.env`/data/secret files gitignored; test fixtures contain obvious dummy strings only. |
| Demo is repeatable | ✅ `scripts/dev.sh`, `scripts/seed_demo.py`, `tests/e2e/make-demo-media.mjs`, `tests/e2e/make-sprite-demo.mjs`, `docs/demo-script.md`, `docs/demo/orbit-demo.mp4`, `docs/demo/orbit-sprite-demo.mp4`, `docs/demo/orbit-sprite-demo-voice/` (HyperFrames project with narration + music). |
| Published repository, live demo, video | ✅ Public repo <https://github.com/bolajiev/orbit>; live Sprite <https://orbit-agent-cafba.sprites.app> with demo account; voiced video `docs/demo/orbit-sprite-demo-voice/orbit-sprite-demo-voice.mp4`. |
| Social post tagging @flydotio + official submission | ⚠️ Pending — share a post tagging @flydotio and submit via the [official Google Form](https://docs.google.com/forms/d/e/1FAIpQLSfyfa0GMCBakU0rt54H54aFKYaVroS7R0yL96fNtbItREuRxg/viewform); prefilled answers and rule checklist in [docs/submission.md](submission.md). |

## Remaining work

The runtime is now verified live on a real Fly.io Sprite with a real connected Sprites Connector and a real Sprite Automation. Remaining items are:
- repository, live demo and video are published; post the demo tagging **@flydotio** and file the official submission via the [official Google Form](https://docs.google.com/forms/d/e/1FAIpQLSfyfa0GMCBakU0rt54H54aFKYaVroS7R0yL96fNtbItREuRxg/viewform) before midnight PST Jan 1, 2027;
- optionally connect GitHub/Box OAuth live (interactive consent) to replace the custom API connector for the workspace-upload use case;
- optionally add login rate limiting for production hardening (the voiced demo video is already narrated, scored and captioned).
