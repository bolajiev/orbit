# Hack-mas 2026 Submission Pack

Official submission form (live since Dec 26):
<https://docs.google.com/forms/d/e/1FAIpQLSfyfa0GMCBakU0rt54H54aFKYaVroS7R0yL96fNtbItREuRxg/viewform>

Deadline: **before midnight PST Friday, January 1, 2027** (08:00 WAT Saturday, January 2).

## Required form fields — ready answers

| Field | Ready value |
|---|---|
| Your name | _Your name_ |
| Email address | _Your email_ |
| Fly.io account email (if different) | `jimohvictor2007@gmail.com` (official Fly.io account, admin of org `johnn-562`) |
| What is your agent called? | **Orbit** |
| What does your agent do? | Orbit is a persistent personal operating agent that turns natural-language goals into bounded plans, executes real tools on a Fly.io Sprite, preserves memory and task state across browser closes and restarts, produces sourced Markdown deliverables, and keeps external writes behind approval. It uses a real Sprites Connector through the gateway and real Fly.io Sprite Automations for schedules. |
| Which Sprites connector(s) did you use? | Custom API Sprites Connector `fly-machines` (provider `custom_api`) through the Sprites Gateway — authenticated read-only request to `GET /apps/orbit-personal-agent/machines` on the Fly.io Machines API, returning HTTP 200. GitHub/Box adapters are implemented and tested against a local gateway double, but are not connected live. |
| Link to your code (public GitHub repo) | https://github.com/bolajiev/orbit |
| Link to your demo | https://orbit-agent-cafba.sprites.app — public live Sprite; demo login `demo@orbit.local` / `orbit-demo-2026`. Public 2-minute voiced walkthrough: https://github.com/bolajiev/orbit/blob/master/docs/demo/orbit-sprite-demo-voice/orbit-sprite-demo-voice.mp4 |
| Link to your social post tagging @flydotio | **Still required — post from your account and paste the URL here.** |
| Anything else for judges? | See suggested note below. |

Suggested optional note:

> Orbit is live on Fly.io Sprite `orbit-agent` (https://orbit-agent-cafba.sprites.app). Demo login: `demo@orbit.local` / `orbit-demo-2026`. Real connector proof: https://github.com/bolajiev/orbit/blob/master/docs/connector-proof.md (refreshed live 2026-12-27/28, HTTP 200 through the Sprites gateway). Real Sprite Automations are registered and have fired naturally (`0 9 * * *` UTC, exit 0). Voiced 2-minute demo video: https://github.com/bolajiev/orbit/blob/master/docs/demo/orbit-sprite-demo-voice/orbit-sprite-demo-voice.mp4.

## Social post draft (required)

Post on X, Bluesky, LinkedIn, or Reddit and tag **@flydotio**:

> Meet Orbit — a persistent personal operating agent built for @flydotio Hack-mas 2026. It runs on a Fly.io Sprite, uses a real Sprites Connector through the gateway, keeps memory and task state alive after you close the tab, and turns goals into sourced reports and schedules. Code + demo: https://github.com/bolajiev/orbit

For LinkedIn/Reddit, add:

> Live demo: https://orbit-agent-cafba.sprites.app (demo@orbit.local / orbit-demo-2026) · 2-minute voiced walkthrough: https://github.com/bolajiev/orbit/blob/master/docs/demo/orbit-sprite-demo-voice/orbit-sprite-demo-voice.mp4

## Rule compliance check (checked 2026-12-28)

| Official rule | Status | Evidence / note |
|---|---|---|
| Runs on a Fly.io Sprite | ✅ | Sprite `orbit-agent`, service `http` on port 3010, health 200, cold-restart persistence verified |
| Uses at least one real Sprites Connector | ✅ | `fly-machines` custom API connector through `sprites_gateway`; live proof request HTTP 200 (2026-12-27T23:54:04Z); live test endpoint HTTP 200 (2026-12-27T23:55:56Z) |
| Your project must be built during Hack-mas (Dec 26–Jan 1) | ⚠️ See note | Original implementation commits are dated Dec 22–25 before the official window opened. Real in-window work is committed Dec 26 (review fixes) and Dec 28 (refreshed proof, screenshots, submission docs). History is retained transparently; confirm with organizers if this affects eligibility. |
| Needs a Fly.io account | ✅ | Account exists; apps deployed |
| Each submission needs code link, demo, short description | ✅ | GitHub repo, public live Sprite + voiced video, description above |
| Share post tagging @flydotio | ❌ Pending | User must post and paste URL into form |
| Submit the form before midnight PST Jan 1 | ❌ Pending | Form link above |
| Projects follow Fly.io ToS | ✅ No known violations | Standard web app/agent; no secrets in repo |
| Country eligibility restrictions | Confirm yourself | Official page lists excluded jurisdictions; verify your location/eligibility |

## Additional live evidence (2026-12-27/28 UTC)

- Connector proof refreshed inside Sprite: `GET /apps/orbit-personal-agent/machines` → HTTP 200 in 370 ms.
- Live integration test endpoint: `POST /api/integrations/fly-machines/test` → HTTP 200, `custom api items=1`.
- Sprite Automations natural tick observed: both daily automations ran at `2026-12-27T09:00:01–02Z` with exit 0. Demo schedule `sch_093668d529824003` created task `tsk_1a7222f9aeff46e5` (completed with deliverable); its `task.created` event carries `schedule_id`.
- Latest corrected demo research task `tsk_9896a7501dbd4ab6`: 3 sources (Neura Robotics, Universal Robots, Mantis Robotics), 9,133-byte report, no SharkNinja/X Square Robot/USRobotics.
- Landing/login screenshots refreshed from live Sprite after the copy fix.
