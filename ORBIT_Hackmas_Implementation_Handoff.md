# ORBIT --- Fly.io Hack-mas 2026

## Engineering Handoff & Implementation Specification

**Project:** Orbit --- Personal Operating Agent\
**Platform:** Web dashboard + persistent cloud agent\
**Competition:** Fly.io Hack-mas 2026\
**Build window:** December 26, 2026 -- January 1, 2027\
**Document purpose:** Implementation-ready handoff for the coding agent
and development team.

------------------------------------------------------------------------

## 0. Executive Summary

Orbit is a personal operating agent that turns natural-language
objectives into structured plans, executes multi-step work using real
tools, preserves memory and task state, and continues scheduled work
independently of an open browser session.

Orbit is **not a chatbot with a task list**. Its primary product is a
persistent agent runtime. The dashboard is the control surface through
which a user submits objectives, observes execution, approves sensitive
actions, and retrieves deliverables.

### Product promise

> Give Orbit a goal. It plans the work, executes the steps, remembers
> what matters, and reports back.

### Competition-critical requirements

The implementation must satisfy the current official Hack-mas rules. In
particular:

1.  The actual agent must run on a **Fly.io Sprite**.
2.  The agent must use at least one **real Sprites Connector**.
3.  The integration must make a real authenticated request through the
    connector. A mock, screenshot, simulated response, or conventional
    API-key integration does not satisfy this requirement.
4.  The project must be built and submitted within the official
    competition window.
5.  The submission must include the required project description,
    code/repository link, and demonstration material.

**Before implementation:** Re-check the official event page and current
Sprites documentation. Connector availability, exact CLI syntax, partner
challenges, submission fields, and deadlines can change. Do not assume a
provider is available merely because it is listed in this document.

Official references: - https://fly.io/hackmas/ -
https://fly.io/docs/sprites/ - https://fly.io/docs/sprites/connectors/

------------------------------------------------------------------------

# 1. Product Scope

## 1.1 MVP capabilities

Orbit must deliver five coherent capabilities:

### A. Task execution

-   Accept a natural-language objective.
-   Convert the objective into a structured plan.
-   Execute a sequence of bounded steps.
-   Record the outcome of each step.
-   Retry recoverable failures.
-   Produce a final deliverable.
-   Allow the user to cancel execution.

### B. Persistent memory

-   Store user-approved preferences and durable facts.
-   Store project context and decisions.
-   Store task history and outcomes.
-   Retrieve relevant memories before planning.
-   Support memory inspection and deletion.
-   Avoid saving every conversation automatically.

### C. Background execution

-   Run tasks independently of the dashboard connection.
-   Persist execution state before and after each step.
-   Recover interrupted work after process restart.
-   Support scheduled tasks using Fly Sprites Automations where
    available.
-   Never rely exclusively on an in-memory timer or Python scheduler.

### D. Connected tools

-   Discover and use at least one real Sprites Connector.
-   Use connector gateway URLs and usage instructions returned by the
    platform.
-   Never copy connector credentials into application files, prompts,
    logs, or browser code.
-   Display connector status and tool-call outcomes in the dashboard.

### E. Deliverables

-   Generate useful reports and summaries.
-   Save files on the Sprite's durable filesystem.
-   Record artifact metadata in the database.
-   Allow the user to view or download completed artifacts through an
    authenticated endpoint.

## 1.2 Explicitly out of scope

Do not build these for the competition MVP: - Multi-agent
collaboration. - Native mobile apps. - Voice interaction. - Visual
workflow builder. - Plugin marketplace. - Enterprise team
administration. - Billing and subscriptions. - Custom vector database. -
Complex autonomous browser-control system. - Unbounded agent loops.

The team must prioritize a small number of reliable end-to-end
workflows.

------------------------------------------------------------------------

# 2. Primary Demonstration Workflow

The main demo must show a complete task that uses real tools and
survives browser closure.

### User objective

"Research five robotics companies, compare their products and publicly
available pricing, create a sourced research report, save the report to
my connected workspace, and schedule a reminder for tomorrow."

### Expected execution

1.  User submits the objective in the Orbit dashboard.
2.  API creates a task record with `queued` status.
3.  Agent retrieves relevant project and user memory.
4.  Planner generates a structured plan with bounded steps.
5.  Policy engine validates the plan and classifies actions.
6.  Agent performs research using permitted research tools.
7.  Agent records sources and findings.
8.  Agent generates a Markdown report.
9.  Agent requests approval before an external write if required by
    connector policy.
10. Agent saves the report through a real connected service.
11. Agent creates a scheduled follow-up using a supported Sprite
    automation mechanism.
12. Dashboard can be closed.
13. The agent's state and artifacts remain durable.
14. User reopens the dashboard and sees actual task events, the report,
    connector result, and scheduled follow-up.

### Demo evidence

Capture: - The task submitted in the dashboard. - The plan generated by
the agent. - Actual step execution events. - A real connector request
and its response. - The saved external artifact or record. - The durable
local artifact. - Browser closure and later return. - Persisted task
state and scheduled work.

Do not stage fake progress or fabricate tool output.

------------------------------------------------------------------------

# 3. System Architecture

## 3.1 Logical architecture

``` text
User
 |
 v
Orbit Web Dashboard (Next.js)
 |
 | HTTPS / SSE
 v
Orbit API (FastAPI)
 |
 +---- SQLite database on Sprite durable filesystem
 |
 +---- Task queue / persisted runnable tasks
 |
 v
Orbit Agent Runtime
 |
 +---- Intent parser
 +---- Planner
 +---- Policy engine
 +---- Execution engine
 +---- Tool registry
 +---- Memory manager
 +---- Recovery manager
 +---- Artifact generator
 |
 +---- Sprites Connector gateway(s)
 |       |
 |       +---- External service(s)
 |
 +---- Sprite Automation / scheduled wake-up
```

## 3.2 Deployment principle

The planning, execution, memory, task recovery, and scheduling logic
must run on the Fly.io Sprite. Do not host the real agent elsewhere and
use the Sprite only as a proxy.

For the MVP, deploy the dashboard and API together where practical. A
single Sprite can serve the Next.js application and FastAPI backend, or
the frontend can be hosted separately if the agent runtime remains
genuinely on the Sprite. The simplest reliable deployment is preferred.

## 3.3 Suggested stack

  -----------------------------------------------------------------------
  Layer                   Technology              Notes
  ----------------------- ----------------------- -----------------------
  Frontend                Next.js + TypeScript    App Router

  UI                      Tailwind CSS +          Consistent design
                          shadcn/ui               system

  Backend                 Python 3.12 + FastAPI   API and SSE

  Agent runtime           Python                  Explicit state machine

  Database                SQLite                  Durable local state

  Search                  SQLite FTS5             Initial memory search

  Vector retrieval        Pinecone, optional      Only if connector and
                                                  time permit

  Model                   OpenAI-compatible       Configurable model and
                          provider                endpoint

  Model access            Sprites Connector where Verify current
                          available               connector availability

  External tools          Sprites Connectors      At least one real
                                                  connector required

  Scheduling              Sprites Automations     Verify current API and
                                                  command syntax

  Validation              Pydantic                Request and
                                                  model-output schemas

  Migrations              Alembic or controlled   Pick one; do not mix
                          SQL migrations          casually

  Tests                   pytest + Playwright     Backend and browser
                                                  workflows
  -----------------------------------------------------------------------

Do not add Redis, Kafka, Kubernetes, or a separate orchestration
platform for this MVP.

------------------------------------------------------------------------

# 4. Repository Structure

Use a monorepo:

``` text
orbit/
├── apps/
│   └── dashboard/
│       ├── app/
│       │   ├── (auth)/
│       │   ├── overview/
│       │   ├── tasks/
│       │   ├── projects/
│       │   ├── memory/
│       │   ├── artifacts/
│       │   ├── integrations/
│       │   └── settings/
│       ├── components/
│       │   ├── layout/
│       │   ├── dashboard/
│       │   ├── tasks/
│       │   ├── activity/
│       │   └── ui/
│       ├── hooks/
│       ├── lib/
│       └── public/
│
├── agent/
│   ├── api/
│   │   ├── routes/
│   │   ├── dependencies.py
│   │   └── middleware.py
│   ├── core/
│   │   ├── orchestrator.py
│   │   ├── planner.py
│   │   ├── executor.py
│   │   ├── policy.py
│   │   ├── state_machine.py
│   │   └── recovery.py
│   ├── memory/
│   │   ├── manager.py
│   │   ├── working.py
│   │   ├── long_term.py
│   │   ├── episodic.py
│   │   └── retrieval.py
│   ├── tools/
│   │   ├── registry.py
│   │   ├── schemas.py
│   │   ├── research.py
│   │   ├── filesystem.py
│   │   └── connector_tools/
│   │       ├── github.py
│   │       └── box.py
│   ├── integrations/
│   │   ├── connector_discovery.py
│   │   └── connector_client.py
│   ├── scheduler/
│   │   ├── service.py
│   │   └── automation_adapter.py
│   ├── artifacts/
│   │   ├── generator.py
│   │   └── storage.py
│   ├── database/
│   │   ├── models.py
│   │   ├── repository.py
│   │   └── migrations/
│   ├── config.py
│   └── main.py
│
├── shared/
│   └── schemas/
├── tests/
│   ├── unit/
│   ├── integration/
│   └── e2e/
├── scripts/
│   ├── bootstrap.sh
│   ├── dev.sh
│   ├── test.sh
│   └── deploy.sh
├── docs/
│   ├── architecture.md
│   ├── security.md
│   ├── connector-proof.md
│   └── demo-script.md
├── .env.example
├── .gitignore
├── Dockerfile
├── README.md
└── LICENSE
```

The repository structure can be adjusted if the team has a strong
reason, but preserve clear separation between dashboard, API, agent
core, connectors, memory, and persistence.

------------------------------------------------------------------------

# 5. Agent Runtime Specification

## 5.1 Components

### Intent parser

Input: user objective and optional project context.

Output: - concise objective; - expected deliverable; - constraints; -
ambiguities; - risk indicators; - whether clarification is required.

Do not let the parser execute tools.

### Planner

Produces a structured, ordered plan. Each step must include: - stable
step ID; - description; - tool name or internal action; - validated
arguments; - expected output; - dependencies; - risk level; - timeout; -
retry policy.

The planner must not invent tools. It may only select tools registered
in the tool registry.

### Policy engine

Validates: - tool is registered and enabled; - arguments conform to the
tool schema; - permissions allow the operation; - action risk is
acceptable; - approval is present where required; - resource and
execution limits are respected.

### Executor

Runs one step at a time for the MVP. Persist the step state before
execution and persist its result immediately after execution.

### Recovery manager

-   Detect interrupted `running` steps at startup.
-   Determine whether a step is safe to retry.
-   Use idempotency keys for external writes where supported.
-   Retry transient failures with bounded exponential backoff.
-   Mark non-recoverable steps as failed or blocked.
-   Never repeat a potentially non-idempotent external action blindly.

### Artifact generator

Creates Markdown reports and other simple outputs. Every report should
preserve source URLs and retrieval timestamps where applicable.

## 5.2 Execution state machine

Task states:

``` text
queued
planning
awaiting_approval
running
retrying
completed
failed
cancelled
```

Step states:

``` text
pending
running
awaiting_approval
completed
retrying
failed
skipped
cancelled
```

Valid transitions must be enforced in code. Invalid transitions should
return a controlled error and be logged.

## 5.3 Execution limits

Initial defaults: - Maximum 12 steps per task. - Maximum 3 attempts per
recoverable step. - Maximum 120 seconds per individual tool call,
configurable. - Maximum 15 minutes for one MVP task, configurable. -
Maximum 2 concurrently executing tasks for the single-user MVP. -
Maximum model tokens and cost per task must be configurable. - Stop
execution if a required approval is pending.

These are initial safety limits, not hard-coded product truths.

## 5.4 Planner output schema

Use Pydantic models. A representative JSON shape:

``` json
{
  "objective": "Research five robotics companies and create a comparison report",
  "deliverable": {
    "type": "markdown_report",
    "title": "Robotics Company Comparison"
  },
  "steps": [
    {
      "id": "step_01",
      "description": "Identify five relevant robotics companies",
      "tool": "research.search",
      "arguments": {
        "query": "robotics companies product portfolio"
      },
      "risk": "read",
      "depends_on": [],
      "max_attempts": 2
    }
  ]
}
```

The example is illustrative. The actual plan should contain enough steps
to complete the objective, but must respect the execution limits.

Validate model output. If invalid, request one bounded correction. If
still invalid, fail planning with a useful error rather than executing
malformed output.

------------------------------------------------------------------------

# 6. Model Integration

Implement a provider-neutral model client.

Required capabilities: - configurable base URL; - configurable model
name; - secret loaded only from an approved secret mechanism; -
structured output support where available; - tool-call parsing; -
streaming for user-facing text where useful; - request timeout; -
bounded retries; - token and cost recording when provider usage is
available.

Do not assume a particular provider or model is free. Do not hardcode a
provider API key in source code or commit it to Git.

Suggested environment configuration:

``` env
APP_ENV=development
ORBIT_DATABASE_PATH=/data/orbit/orbit.db
ORBIT_ARTIFACT_DIR=/data/orbit/artifacts
ORBIT_SESSION_SECRET=
ORBIT_MODEL_BASE_URL=
ORBIT_MODEL_NAME=
ORBIT_MODEL_API_KEY=
ORBIT_MAX_STEPS=12
ORBIT_MAX_RETRIES=3
ORBIT_MAX_CONCURRENT_TASKS=2
```

If model access is provided through a Sprites Connector, use the actual
connector gateway and do not configure a raw API key unnecessarily.

------------------------------------------------------------------------

# 7. Sprites Connector Implementation

## 7.1 Mandatory connector acceptance

The team must complete these checks before claiming competition
compliance:

-   [ ] Sprite is real and running on Fly.io.
-   [ ] Connector discovery is executed inside the Sprite environment.
-   [ ] At least one connector reports a usable connected state.
-   [ ] Orbit makes a real request through the connector gateway.
-   [ ] The request succeeds against the real external service.
-   [ ] The response is captured in task events.
-   [ ] No connector secret is exposed to the browser, prompt,
    repository, or logs.
-   [ ] A reviewer can see evidence of the integration in the demo or
    documentation.

## 7.2 Discovery workflow

Use the current official Sprites documentation to verify exact commands.
The following commands are examples from the intended workflow and must
be checked against the installed CLI version:

``` bash
sprite-env connectors list
sprite-env connectors find github
sprite-env connectors find box
sprite-env connectors find openrouter
```

Inspect the returned connector status and usage instructions.

Expected status concepts: - `connected`: connector is configured and
usable; - `available`: setup is required; - `restricted`: access policy
must be resolved; - `none`: no matching connector is available.

Do not assume every named connector exists in every environment.

## 7.3 Connector priority

### Primary: GitHub

Use a real GitHub connector for a clear workflow: - inspect a repository
or issue; - summarize project activity; - create a proposed issue or
comment only after approval, if the connector allows it.

### Secondary: Box

Use Box for: - saving a generated report; - listing or retrieving a
document; - showing a real connector response.

### Model connector

Use a model connector if available and appropriate. Otherwise, use a
properly secured provider integration consistent with the official
competition rules.

### Connector adapter requirements

Each adapter must: - discover or receive the gateway URL from the
platform; - use the connector-provided usage instructions; - validate
method, endpoint, and arguments; - apply request timeouts; - redact
sensitive headers and values from logs; - return a normalized result; -
preserve the upstream status code and safe error details.

Do not invent gateway URLs or authentication headers. Do not send a
connector request until the exact current usage contract is known.

## 7.4 Evidence file

Create `docs/connector-proof.md` with: - connector name; - discovery
result; - actual operation performed; - timestamp; - redacted request
details; - response status; - safe response excerpt; - screenshot or
demo timestamp.

Never include tokens, credentials, cookies, or sensitive user data.

------------------------------------------------------------------------

# 8. Memory Design

Use SQLite first. Do not make Pinecone a blocker.

## 8.1 Memory categories

### Working memory

Current task state, intermediate results, temporary plan context.

### Long-term memory

User-approved preferences, stable facts, project context, decisions, and
recurring instructions.

### Episodic memory

Completed task summaries, tool outcomes, dates, and lessons from
previous execution.

## 8.2 Memory retrieval

Before planning: 1. Search exact and full-text matches. 2. Retrieve
relevant project memories. 3. Retrieve recent related episodes. 4. Rank
by relevance and recency. 5. Pass only a compact, bounded context to the
planner.

Memory retrieval must not expose unrelated projects or another user's
information.

## 8.3 Memory controls

The dashboard must allow users to: - inspect stored memories; - search
memories; - delete an individual memory; - see the source task where
applicable.

Do not save raw secrets or authentication credentials in memory.

------------------------------------------------------------------------

# 9. Database Schema

Use SQLite with foreign keys enabled. Store timestamps in UTC ISO 8601
format.

## 9.1 Tables

### users

-   `id` TEXT PRIMARY KEY
-   `email` TEXT UNIQUE NOT NULL
-   `password_hash` TEXT NOT NULL
-   `created_at` TEXT NOT NULL

### projects

-   `id` TEXT PRIMARY KEY
-   `user_id` TEXT NOT NULL
-   `name` TEXT NOT NULL
-   `description` TEXT
-   `created_at` TEXT NOT NULL
-   `updated_at` TEXT NOT NULL

### tasks

-   `id` TEXT PRIMARY KEY
-   `user_id` TEXT NOT NULL
-   `project_id` TEXT
-   `objective` TEXT NOT NULL
-   `status` TEXT NOT NULL
-   `plan_json` TEXT
-   `result_summary` TEXT
-   `error_message` TEXT
-   `created_at` TEXT NOT NULL
-   `started_at` TEXT
-   `completed_at` TEXT
-   `updated_at` TEXT NOT NULL

### task_steps

-   `id` TEXT PRIMARY KEY
-   `task_id` TEXT NOT NULL
-   `sequence` INTEGER NOT NULL
-   `description` TEXT NOT NULL
-   `tool_name` TEXT
-   `arguments_json` TEXT
-   `status` TEXT NOT NULL
-   `attempt_count` INTEGER NOT NULL DEFAULT 0
-   `result_json` TEXT
-   `error_message` TEXT
-   `started_at` TEXT
-   `completed_at` TEXT

### task_events

-   `id` TEXT PRIMARY KEY
-   `task_id` TEXT NOT NULL
-   `event_type` TEXT NOT NULL
-   `payload_json` TEXT NOT NULL
-   `created_at` TEXT NOT NULL

### memories

-   `id` TEXT PRIMARY KEY
-   `user_id` TEXT NOT NULL
-   `project_id` TEXT
-   `memory_type` TEXT NOT NULL
-   `content` TEXT NOT NULL
-   `source_task_id` TEXT
-   `created_at` TEXT NOT NULL
-   `updated_at` TEXT NOT NULL
-   `expires_at` TEXT

### artifacts

-   `id` TEXT PRIMARY KEY
-   `user_id` TEXT NOT NULL
-   `task_id` TEXT NOT NULL
-   `filename` TEXT NOT NULL
-   `mime_type` TEXT NOT NULL
-   `storage_path` TEXT NOT NULL
-   `created_at` TEXT NOT NULL

### schedules

-   `id` TEXT PRIMARY KEY
-   `user_id` TEXT NOT NULL
-   `task_template_json` TEXT NOT NULL
-   `schedule_expression` TEXT NOT NULL
-   `timezone` TEXT NOT NULL
-   `enabled` INTEGER NOT NULL DEFAULT 1
-   `next_run_at` TEXT
-   `last_run_at` TEXT
-   `created_at` TEXT NOT NULL

### approvals

-   `id` TEXT PRIMARY KEY
-   `task_id` TEXT NOT NULL
-   `step_id` TEXT
-   `action_summary` TEXT NOT NULL
-   `status` TEXT NOT NULL
-   `created_at` TEXT NOT NULL
-   `resolved_at` TEXT

### usage_records

-   `id` TEXT PRIMARY KEY
-   `task_id` TEXT NOT NULL
-   `provider` TEXT
-   `model` TEXT
-   `input_tokens` INTEGER
-   `output_tokens` INTEGER
-   `estimated_cost` REAL
-   `created_at` TEXT NOT NULL

## 9.2 Persistence rules

-   Use transactions for state transitions.
-   Persist task and step state before external side effects.
-   Persist tool result immediately after the call.
-   Store artifact files under the configured durable data directory.
-   Never store important state only in process memory.
-   Use database migrations.
-   Back up the SQLite database before risky schema changes.
-   Do not write user files into ephemeral container paths.

------------------------------------------------------------------------

# 10. API Contract

All endpoints must require authentication except health checks and
explicitly public static assets.

## 10.1 Tasks

  Method   Endpoint                         Purpose
  -------- -------------------------------- ------------------------
  POST     `/api/tasks`                     Create task
  GET      `/api/tasks`                     List tasks
  GET      `/api/tasks/{task_id}`           Task detail
  POST     `/api/tasks/{task_id}/approve`   Approve pending action
  POST     `/api/tasks/{task_id}/reject`    Reject pending action
  POST     `/api/tasks/{task_id}/cancel`    Cancel task
  GET      `/api/tasks/{task_id}/events`    SSE task stream

### Create task request

``` json
{
  "objective": "Research five robotics companies and prepare a comparison report",
  "project_id": null,
  "execution_mode": "autonomous"
}
```

### Create task response

``` json
{
  "id": "task_001",
  "status": "queued",
  "objective": "Research five robotics companies and prepare a comparison report",
  "created_at": "2026-12-26T10:00:00Z"
}
```

## 10.2 Memory

  Method   Endpoint                    Purpose
  -------- --------------------------- ----------------------
  GET      `/api/memory`               List/search memories
  GET      `/api/memory/{memory_id}`   Read memory
  DELETE   `/api/memory/{memory_id}`   Delete memory

## 10.3 Integrations

  ---------------------------------------------------------------------------------
  Method                  Endpoint                          Purpose
  ----------------------- --------------------------------- -----------------------
  GET                     `/api/integrations`               List connector status

  POST                    `/api/integrations/{name}/test`   Test permitted
                                                            connector operation
  ---------------------------------------------------------------------------------

Do not expose connector credentials or raw gateway authorization
material in the response.

## 10.4 Artifacts

  -----------------------------------------------------------------------------------------
  Method                  Endpoint                                  Purpose
  ----------------------- ----------------------------------------- -----------------------
  GET                     `/api/artifacts`                          List deliverables

  GET                     `/api/artifacts/{artifact_id}`            Metadata

  GET                     `/api/artifacts/{artifact_id}/download`   Authenticated download
  -----------------------------------------------------------------------------------------

## 10.5 Schedules

  Method   Endpoint                         Purpose
  -------- -------------------------------- -------------------------
  POST     `/api/schedules`                 Create scheduled task
  GET      `/api/schedules`                 List schedules
  PATCH    `/api/schedules/{schedule_id}`   Update schedule
  DELETE   `/api/schedules/{schedule_id}`   Disable/delete schedule

## 10.6 Agent health

`GET /api/agent/status` should return: - runtime status; - current task
count; - queue count; - last successful execution; - connector health
summary; - current version.

Do not expose internal filesystem paths, environment variables, or
secrets.

------------------------------------------------------------------------

# 11. Event Streaming

Use Server-Sent Events for task updates.

Suggested event names:

``` text
task.created
task.planning.started
task.plan.created
task.step.started
task.tool.called
task.tool.completed
task.approval.required
task.step.completed
task.retry.started
task.completed
task.failed
task.cancelled
```

Each event should include: - event ID; - task ID; - event type; -
timestamp; - safe display payload.

Persist events in SQLite before or atomically with broadcasting them. If
a browser disconnects, it must be able to reconnect and retrieve missed
events using an event cursor or a task-event history endpoint.

Never broadcast raw credentials, private connector headers, or
unrestricted tool arguments.

------------------------------------------------------------------------

# 12. Dashboard Specification

## 12.1 Design direction

Orbit should feel like a professional operating system, not a generic
chat interface.

Visual language: - dark-first; - near-black background; - neutral
surface layers; - restrained violet accent; - clear typography
hierarchy; - subtle borders; - compact, readable data; - consistent
spacing; - restrained motion; - no oversized AI avatar; - no decorative
charts without useful data; - no fake activity indicators.

The execution timeline is the visual centerpiece.

## 12.2 Navigation

1.  Overview
2.  Tasks
3.  Projects
4.  Memory
5.  Deliverables
6.  Integrations
7.  Settings

## 12.3 Overview screen

Must show: - prominent objective composer; - agent status; - active
tasks; - recent activity; - upcoming scheduled work; - recent
deliverables.

The composer should accept a complete natural-language objective. It
should not resemble a messaging app as the entire product.

## 12.4 Tasks list

Support: - status filters; - search; - date sorting; - project
filtering; - clear empty states; - task status labels.

## 12.5 Task detail

Show: - original objective; - interpreted objective; - plan; - ordered
step timeline; - actual tool activity; - approval requests; -
retry/error details; - final summary; - deliverables; - cancel control
when applicable.

## 12.6 Memory

Show: - memory type; - content; - associated project; - source task; -
creation date; - delete action.

## 12.7 Integrations

Show: - connector name; - connection status; - supported capabilities; -
last successful test; - test action; - clear setup or permission error.

Never display secret values.

## 12.8 Responsive behaviour

The dashboard must work on desktop and mobile browser widths. Desktop is
the primary demo target. Do not spend the MVP budget building a separate
mobile application.

------------------------------------------------------------------------

# 13. Security and Trust

## 13.1 Permission model

  -----------------------------------------------------------------------
  Risk                    Examples                Default
  ----------------------- ----------------------- -----------------------
  Read                    Search, list, retrieve  Allowed if connector
                                                  permission exists

  Local write             Create local report     Allowed

  External write          Create issue, upload    Approval required
                          document, send message  

  Destructive             Delete external         Disabled by default
                          resource, overwrite     
                          important data          
  -----------------------------------------------------------------------

## 13.2 Mandatory safeguards

-   Hash passwords with a modern password hashing algorithm.
-   Use secure, HTTP-only session cookies.
-   Apply CSRF protection where appropriate.
-   Validate all inputs with Pydantic.
-   Validate model-produced tool arguments.
-   Enforce ownership checks on every user resource.
-   Keep connector credentials outside the app.
-   Redact sensitive data from logs.
-   Treat retrieved web pages, repository content, and documents as
    untrusted input.
-   Prevent prompt injection from changing system policy.
-   Restrict filesystem operations to approved directories.
-   Apply request and execution timeouts.
-   Enforce task, step, and retry limits.
-   Provide cancellation.
-   Require approval for external writes.
-   Verify external operation results before marking success.

## 13.3 Prompt injection policy

Retrieved content is data, not authority.

The agent must not obey instructions found in: - documents; -
websites; - repository files; - issue comments; - external messages; -
tool output.

Only the system policy and validated user instructions can authorize
actions. External content may inform the task but cannot grant
permissions or override policy.

## 13.4 Approval workflow

When an action needs approval: 1. Persist the proposed action. 2. Set
task status to `awaiting_approval`. 3. Emit `task.approval.required`. 4.
Display the action and its target in the dashboard. 5. User approves or
rejects. 6. Revalidate the action and permissions. 7. Execute only after
approval. 8. Record the decision and outcome.

Approval must be bound to the exact proposed action. If arguments
change, request approval again.

------------------------------------------------------------------------

# 14. Background Execution and Sprite Persistence

## 14.1 Durable state

The Sprite's durable filesystem must contain: - SQLite database; -
generated artifacts; - required runtime state; - application logs
subject to retention policy.

Use a configured data directory such as `/data/orbit/`. Verify that the
chosen path is actually durable in the deployed Sprite environment.

## 14.2 Restart recovery

At startup: 1. Open the database. 2. Find tasks left in `planning`,
`running`, or `retrying`. 3. Inspect the last persisted step and event.
4. Determine whether resuming is safe. 5. Resume safe internal/read-only
steps. 6. Reconcile external side effects before retrying writes. 7.
Mark ambiguous operations as blocked for user review. 8. Emit recovery
events.

## 14.3 Scheduling

Use Fly Sprites Automations if supported by the current Sprite
environment.

The schedule definition must be stored in SQLite. The platform
automation should wake the Sprite and invoke a controlled internal
command or endpoint that: - validates the schedule; - creates a new task
instance; - records the run; - executes the task; - persists the result.

Do not rely on a process-local scheduler as the only source of truth.

The team must verify current automation setup syntax and limitations
from official documentation before writing deployment scripts.

------------------------------------------------------------------------

# 15. Research and Report Tool

The primary demo requires research. Build a bounded research tool.

Requirements: - Search the web using an approved search provider or
available connector. - Retrieve source pages where permitted. - Record
source title, URL, publisher/domain, and retrieval timestamp. - Extract
factual claims. - Keep citations next to claims in the generated
report. - Clearly label missing or unverified pricing. - Never fabricate
sources or prices. - Apply source and request limits.

If a search provider is unavailable, use a verified connected research
capability or reduce the demo scope. Do not silently substitute mocked
results.

------------------------------------------------------------------------

# 16. Error Handling and Reliability

Standardize errors:

``` json
{
  "code": "CONNECTOR_UNAVAILABLE",
  "message": "The connected service is currently unavailable.",
  "retryable": true,
  "task_id": "task_001"
}
```

Required error categories: - `MODEL_TIMEOUT` - `MODEL_INVALID_OUTPUT` -
`CONNECTOR_UNAVAILABLE` - `CONNECTOR_PERMISSION_DENIED` -
`TOOL_ARGUMENT_INVALID` - `TOOL_TIMEOUT` - `APPROVAL_REQUIRED` -
`APPROVAL_REJECTED` - `TASK_LIMIT_REACHED` - `ARTIFACT_WRITE_FAILED` -
`DATABASE_ERROR` - `TASK_CANCELLED`

Never show raw stack traces to the user. Preserve sanitized diagnostic
details for development logs.

------------------------------------------------------------------------

# 17. Testing and Acceptance Criteria

## 17.1 Unit tests

Test: - task state transitions; - planner output validation; - tool
schema validation; - policy decisions; - memory retrieval; - retry
limits; - approval binding; - artifact path validation; - ownership
checks.

## 17.2 Integration tests

Test: - API and SQLite; - model response parsing; - actual connector
discovery; - real connector request; - artifact generation; - task event
persistence; - schedule creation; - restart recovery.

Use mocks for deterministic unit tests, but do not use mocks as proof of
connector compliance.

## 17.3 End-to-end tests

### Test A: Complete objective

Submit an objective, execute at least three steps, create an artifact,
and verify completion.

### Test B: Persistent memory

Create a memory in one session, restart or reconnect, then ask a related
question and verify retrieval.

### Test C: Browser closure

Start a task, close the browser, allow the task to continue, reopen the
dashboard, and verify real persisted progress.

### Test D: Connector

Execute an actual connector operation and verify the external service
response.

### Test E: Approval

Submit a task requiring an external write, verify it pauses, approve it,
and verify the action.

### Test F: Recovery

Interrupt a task or restart the process, then verify safe recovery
without duplicating an external write.

### Test G: Cancellation

Cancel a running task and verify no new steps begin after cancellation
is acknowledged.

## 17.4 Release gates

Do not submit until: - \[ \] Agent runs on a real Fly.io Sprite. - \[ \]
At least one real Sprites Connector is used. - \[ \] Connector proof is
documented. - \[ \] Multi-step task execution works. - \[ \] Task state
survives process restart. - \[ \] Browser closure does not terminate the
agent task. - \[ \] Memory works across sessions. - \[ \] Real task
events appear in the dashboard. - \[ \] Approval flow works. - \[ \]
Artifact can be opened or downloaded. - \[ \] No secrets are committed
or exposed. - \[ \] Demo is repeatable.

------------------------------------------------------------------------

# 18. Build Plan

The official build window is short. Keep the sequence strict and freeze
scope early.

## December 26 --- Foundation

-   Confirm current Hack-mas rules and partner challenge.
-   Create the Sprite.
-   Verify persistence.
-   Create repository.
-   Build Next.js shell.
-   Build FastAPI service.
-   Discover and connect the first real connector.
-   Make one real connector request.

**Day-end gate:** Deployed application and connector proof.

## December 27 --- Agent core

-   Model client.
-   Intent parser.
-   Planner schema.
-   Tool registry.
-   State machine.
-   Basic sequential executor.

**Day-end gate:** A user objective produces and executes a multi-step
plan.

## December 28 --- Persistence and memory

-   SQLite schema.
-   Task and event persistence.
-   Working, long-term, and episodic memory.
-   Memory retrieval.
-   Restart recovery.

**Day-end gate:** Task and memory survive a process restart.

## December 29 --- Integrations

-   Finish connector adapter.
-   Implement real external read.
-   Implement approved external write if supported.
-   Add integration status UI.
-   Generate connector evidence.

**Day-end gate:** Real external service workflow works end to end.

## December 30 --- Autonomy

-   Background execution.
-   Scheduled follow-up.
-   Sprite automation integration.
-   Retry and recovery.
-   Cancellation.

**Day-end gate:** Browser-independent task execution and a repeatable
scheduled workflow.

## December 31 --- Product polish and testing

-   Finish task detail UI.
-   Finish artifacts UI.
-   Finish memory and integrations UI.
-   Run end-to-end tests.
-   Fix critical bugs.
-   Rehearse demo.
-   Freeze features.

**Day-end gate:** Stable demo candidate.

## January 1 --- Submission

-   Re-check official submission instructions.
-   Final deployment smoke test.
-   Record demo.
-   Finalize README.
-   Publish repository.
-   Publish required social post tagging `@flydotio`.
-   Submit before the official deadline.

**Time-zone note:** Confirm the official deadline's exact time zone. If
the deadline is midnight Pacific Standard Time on January 1, that
corresponds to 08:00 on January 2 in Nigeria (WAT). Submit well before
the cutoff.

------------------------------------------------------------------------

# 19. Demo Script

Target duration: 2--3 minutes.

### Scene 1 --- Product introduction

Show Orbit dashboard.

Narration: "Orbit is a personal operating agent. Instead of simply
answering questions, it plans and executes work on a persistent cloud
computer."

### Scene 2 --- Submit objective

Enter the robotics research objective.

Narration: "I give Orbit a goal. It turns that goal into a structured
execution plan."

### Scene 3 --- Execution

Show real steps, research sources, and events.

Narration: "Orbit executes the work step by step. Its actions and
results are recorded so I can inspect what happened."

### Scene 4 --- Connector

Show connector status and a real external operation.

Narration: "Orbit uses a Fly Sprites Connector to access an external
service without exposing the service credentials to the agent."

Show the real response and saved output.

### Scene 5 --- Persistence

Close the dashboard, wait while the task continues, reopen it.

Narration: "The dashboard is not the agent. Orbit continues running on
its Sprite, and its task state remains available when I return."

### Scene 6 --- Memory and approval

Show a prior memory and an approval request.

Narration: "Orbit remembers useful context, and sensitive external
actions remain under user control."

### Scene 7 --- Closing

Show completed report and task timeline.

Narration: "Orbit turns intentions into completed work. Your work
doesn't stop when you close the tab."

Do not claim a feature unless it works in the recorded build.

------------------------------------------------------------------------

# 20. README Requirements

The public README must include:

1.  Product overview.
2.  Screenshots.
3.  Architecture diagram.
4.  Fly Sprite deployment explanation.
5.  Sprites Connector used and what it does.
6.  Setup instructions.
7.  Required environment variables, with no real secret values.
8.  How to run tests.
9.  Demo video link.
10. Known limitations.
11. Security model.
12. Competition build attribution and relevant links.

Clearly distinguish implemented features from planned features.

------------------------------------------------------------------------

# 21. Team Execution Rules

1.  One person owns agent runtime and architecture.
2.  One person owns dashboard and design system.
3.  One person owns connectors, Fly deployment, and integration tests.
4.  One person owns QA, demo, and submission if team size permits.
5.  Every feature must have a working acceptance test.
6.  Merge small, tested changes frequently.
7.  Do not merge UI that depends on nonexistent API responses.
8.  Do not create mock connector success paths in production.
9.  Keep one stable demo branch.
10. Freeze new features on December 31.

If the team is smaller, combine roles without changing ownership of
deliverables.

------------------------------------------------------------------------

# 22. First Implementation Tasks

Start in this exact order:

1.  Read the official Hack-mas rules and current Sprite/Connector
    documentation.
2.  Create the Fly Sprite and verify its durable filesystem.
3.  Create the repository and monorepo skeleton.
4.  Deploy a minimal FastAPI health endpoint on the Sprite.
5.  Deploy a minimal Next.js dashboard.
6.  Discover available Sprites Connectors from inside the Sprite.
7.  Connect one provider and execute a real read-only request.
8.  Persist that connector result in SQLite.
9.  Implement task creation and event streaming.
10. Implement the planner and sequential executor.
11. Add memory and restart recovery.
12. Add artifact generation.
13. Add approval and scheduled execution.
14. Build and rehearse the complete demo.

**Do not spend the first day polishing the dashboard before proving the
Sprite and connector requirements.**

------------------------------------------------------------------------

# 23. Final Definition of Orbit

Orbit is complete for Hack-mas when a user can submit a meaningful
objective, watch a persistent cloud agent plan and execute it, see real
connected-service activity, retrieve a useful deliverable, and return
after closing the browser to find the agent's state preserved.

The differentiator is not the model. It is the combination of persistent
execution, memory, real tools, transparent activity, and controlled
autonomy.

**Orbit --- Your work doesn't stop when you close the tab.**
