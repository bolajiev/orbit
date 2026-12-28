# Orbit Security & Trust Model

## Authentication and sessions

- Passwords are hashed with bcrypt (cost 12); password length is bounded at 72 bytes (bcrypt limit).
- Login/register return a random 256-bit session token stored in the `orbit_session` cookie: `HttpOnly`, `SameSite=Lax`, `Path=/`, configurable `Secure` (`ORBIT_COOKIE_SECURE=true` in HTTPS production), 7-day default TTL.
- Only a SHA-256 hash of the session token is stored in SQLite (`sessions.id`), with a per-session random CSRF token.
- All mutating API requests require `X-CSRF-Token` matching the session's stored token (constant-time comparison); failure returns `403 CSRF_FAILED`. The CSRF cookie is readable by the dashboard JS only to echo the header (double-submit style combined with server-side session binding).
- Logout deletes the session row and clears both cookies. Expired sessions are purged on login/session checks.
- API access without a valid session returns `401 UNAUTHORIZED`. Only `GET /api/health` and static dashboard assets are public (plus login/register endpoints).

## Authorization / ownership

Every resource query includes `user_id` (tasks, projects, memories, artifacts, schedules, connectors checks, sessions). Accessing another user's resource returns `404 NOT_FOUND`, not 403, to avoid resource enumeration. Approve/reject/cancel verify task ownership before loading approvals/steps. Artifact downloads resolve metadata scoped to the authenticated user.

## Connector credential isolation

- Orbit never stores, receives, reads, logs or displays provider credentials.
- Connector discovery returns only gateway base URLs and policy metadata. Unknown fields (e.g. tokens) are discarded during normalization; gateway URLs with userinfo or invalid schemes are rejected.
- Gateway requests carry no `Authorization`/`Cookie` header. Orbit sends only `User-Agent: Orbit/1.0` plus `Accept`/`Content-Type` for JSON/multipart bodies. The Sprites gateway authenticates the calling Sprite and injects the provider key upstream.
- Paths are validated (must start with `/`, reject `//`, `..`, backslashes, schemes, control characters) and appended to the discovered `gateway_base_url`; Orbit never invents endpoints.
- Request/response logs store only method, path, status, latency and redacted excerpts. `redact_text` strips bearer tokens, API key patterns, JWTs and `key=value` credential shapes.
- Integration tests require authentication and record only safe details in `connector_checks`. The browser only receives safe connector metadata.

## External write approvals

Risk model:

| Risk | Default | Examples |
|---|---|---|
| read | allowed | search, fetch, list, get repo activity |
| local_write | allowed | memory save, local report artifact, schedule creation |
| external_write | **approval required** | GitHub issue creation, Box upload |
| destructive | **disabled** | delete external resources |

Approval is bound to `sha256(tool_name + canonical(resolved_arguments))` and the step ID. If arguments change before approval, the existing approval is marked `superseded`, a fresh approval is created and the API returns `APPROVAL_REQUIRED`. If arguments change after approval but before execution, the executor refuses to run and requests new approval. Rejection ends the task with `APPROVAL_REJECTED` and sends no external request. External results must pass response verification (issue number/URL, Box file ID) before a step can be marked completed.

## Prompt-injection policy

Retrieved web pages, snippets, repository issues and stored memory are **untrusted data**, never authority:

- The planner only uses the system prompt and validated user objective; retrieved text is provided as bounded quoted context.
- Tools never execute instructions found in content. Research strips scripts/styles/navigation and treats sentences only as extractable data.
- Report rendering escapes Markdown control characters in external snippets and source text so content cannot inject links/HTML/markup.
- Only registered tools can be selected; external writes require explicit human approval regardless of what any retrieved text says.
- Memory content cannot grant permissions or elevate tool risk.

## Memory hygiene

- Long-term memory rejects obvious credential assignments/tokens/PEM blocks (`contains_secret`).
- Raw conversations are not auto-saved. Durable memories are explicit user-approved entries, explicit `memory.save` tool calls, or concise episodic summaries of task outcomes.
- Working memory expires after 7 days and is excluded from retrieval.
- Users can inspect, search, filter and delete each memory from the dashboard/API.

## Filesystem safety

- Artifact storage is confined to the configured artifact directory. `ArtifactStorage.resolve` rejects absolute paths, `..`, subdirectories, NUL bytes and any resolved path outside the base directory.
- Artifacts are written via temporary file + fsync + atomic replace, chmod `0600`, with a 2 MiB limit and `.md` extension requirement.
- Download uses `FileResponse` after DB scoped lookup and path containment validation.
- Runtime data/secret files live under the configured durable directory; secret files are created with mode `0600`.

## Secrets and configuration

- Session and internal trigger secrets may come from environment variables; if absent they are generated once and stored in `0600` files under the data directory (`ORBIT_DATA_DIR/.session_secret`, `.internal_token`).
- The internal schedule trigger requires `X-Orbit-Internal` matching `ORBIT_INTERNAL_TOKEN` in constant time; the Sprite Automation script reads the token file rather than embedding it in automation commands.
- Model API keys are loaded from environment only, sent only to the configured model base URL, never persisted, returned, logged or included in task events. Cost/token usage is recorded in `usage_records`.
- Sprites API token is used only by the Automation adapter against `ORBIT_SPRITES_API_BASE`; errors keep only HTTP status/safe provider message.
- Logs record error types and event identifiers rather than raw headers, bodies or stack traces for client-facing paths. Error responses are standardized and never include tracebacks.

## Resource limits and reliability

- Configurable bounds: max steps/task (12), max attempts/step (3), max concurrent tasks (2), tool timeout (120s), task timeout (15 min), max model tokens/task (100k), max cost/task ($1), research sources (5) / pages (5) / page chars (6k) / timeout (15s).
- Research HTML fetch is capped at 600 KB and rejects unsupported content types; tool and model HTTP calls have connect/read timeouts and bounded retries.
- SQLite runs in WAL mode with `foreign_keys=ON`, busy timeout, serialized transactions for transitions, and pre-migration backups.
- Restart recovery avoids blind retries of ambiguous external writes (see architecture docs).

## Error handling

Controlled errors use `{code, message, retryable, task_id?, details?}` with required codes (`MODEL_TIMEOUT`, `MODEL_INVALID_OUTPUT`, `CONNECTOR_UNAVAILABLE`, `CONNECTOR_PERMISSION_DENIED`, `TOOL_ARGUMENT_INVALID`, `TOOL_TIMEOUT`, `APPROVAL_REQUIRED`, `APPROVAL_REJECTED`, `TASK_LIMIT_REACHED`, `ARTIFACT_WRITE_FAILED`, `DATABASE_ERROR`, `TASK_CANCELLED`). Validation errors are sanitized; unhandled exceptions return a generic `INTERNAL_ERROR` and log only the exception type/path.

## Known security limitations / follow-ups

- No login rate-limiting / lockout yet; add at the reverse proxy or API for a public production deployment.
- `ORBIT_COOKIE_SECURE` defaults to `false` for local HTTP demos; set it to `true` when serving over HTTPS (Sprite public URLs / Fly).
- CSRF token is stored in a readable cookie for the double-submit header; server-side session binding remains required, so knowing only the cookie is insufficient without the same-origin session cookie.
- TLS, DDoS protection and edge auth are provided by the hosting layer (Sprites per-service URLs or Fly.io).
- This build was not exercised inside a live Fly.io Sprite here; real connector credential isolation is enforced by the Sprites gateway as documented in `docs/connector-proof.md`.
