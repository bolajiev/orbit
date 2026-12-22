# Sprites Connector Proof

## Status: NOT EXECUTED YET (requires a real Fly.io Sprite)

**Connector:** none (no connector gateway was reachable in the build environment)  
**Discovery result:** `unavailable` — `http://sprite.internal/v1/gateway/list` does not resolve in this plain Linux development VM  
**Real external request:** not made  
**Reason:** Orbit was implemented and tested on a Linux VM without a Fly.io account or Sprite runtime. No connector credentials exist here, and no connector request is fabricated to look like compliance evidence.  
**Evidence generator ready:** `scripts/connector_proof.py` (run inside a Sprite)  
**Timestamp of this honest status:** 2026-12-22T02:50Z

This file intentionally contains **no** tokens, credentials, cookies, or invented responses. Running `scripts/connector_proof.py` inside a Sprite replaces it with real evidence: connector name, connection ID, discovery result, operation, timestamp, redacted request, upstream HTTP status, safe response excerpt, and demo/screenshot timestamp.

## What was verified locally (adapter verification only — NOT competition compliance)

These tests use a clearly labeled local HTTP double, not a Sprites gateway:

| Verification | Location | What it proves |
|---|---|---|
| Discovery payload normalization, invalid URL → restricted, unknown credential fields dropped | `tests/unit/test_connector_discovery.py` | No secret leaks; no fabricated connected state when unreachable |
| Gateway client path validation, no Authorization/Cookie headers, header allow-list | `tests/unit/test_connector_discovery.py`, `tests/integration/test_connector_flows.py` | Safe gateway request construction |
| GitHub read task through gateway URL + response/event capture | `tests/integration/test_connector_flows.py::test_github_read_task_through_connector_gateway` | Tool adapter, normalized result, task events with `upstream_status` |
| GitHub external write: approval pause, argument-change supersede, approve executes once, reject sends nothing | `tests/integration/test_connector_flows.py::test_github_issue_external_write_requires_bound_approval_and_can_be_rejected` | Approval binding and verification |
| Box report upload approval + multipart upload + verified file ID | `tests/integration/test_connector_flows.py::test_box_upload_external_write_approval_and_verification` | Box adapter + deliverable upload |
| Integrations API/UI status, test connection, last successful/failed checks | `tests/integration/test_connector_flows.py::test_integration_status_and_read_only_tests`, `tests/e2e/specs/approval.spec.ts` | Truthful dashboard status and test buttons |
| Recovery: in-flight external write blocks for review instead of retrying blindly | `tests/integration/test_cancel_recovery.py::test_restart_recovery_blocks_ambiguous_external_write_for_review` | Safety of recovery |

In the local demo runtime (no gateway), the Integrations page truthfully displays **“No Sprites connector gateway detected in this runtime”** and the task timeline records `connector.status` → `mode: unavailable`. See `docs/screenshots/integrations.png`.

## Procedure to generate real proof inside a Sprite

1. Create a Sprites 2 Sprite and deploy Orbit (`scripts/deploy.sh` inside the Sprite; see `docs/architecture.md`).
2. In the Fly.io dashboard open **Connectors**, connect GitHub (OAuth) or Box (OAuth/API key), and grant the Orbit Sprite access via name prefix, label, or allow-all. Verify inside the Sprite:
   ```bash
   sprite-env connectors list
   sprite-env connectors find github
   ```
   Check that `match` is `connected` and note it (the gateway base URL is returned by discovery).
3. Run the real read-only operation through the gateway:
   ```bash
   /opt/orbit/.venv/bin/python /opt/orbit/scripts/connector_proof.py --provider github
   ```
   (or `--provider box`). The script:
   - refreshes connector discovery via `http://sprite.internal/v1/gateway/list`;
   - requires a `connected` entry (exits non-zero without writing fake evidence otherwise);
   - calls `GET /rate_limit` (GitHub) or `GET /2.0/folders/0/items` (Box) through the discovery-provided gateway URL;
   - requires a 2xx response;
   - writes `docs/connector-proof.md` with the evidence below, redacting any secret-like strings.
4. Also open the Orbit **Integrations** page and click **Test connection** for the connector; the recorded check (`last_checks`) becomes additional evidence and the success is visible in the UI.
5. Optional approval proof: submit “Open a GitHub issue in `<owner>/<repo>` titled `Orbit connector proof` about verified connector write” and capture the **Approval required** panel, approval, and verified issue URL from the completion summary. The issue number/URL is returned by the real GitHub API through the gateway.

## Required evidence fields written by the script

- connector name + connection ID
- discovery result (`connected`, source, timestamp)
- actual operation performed (read-only endpoint)
- request timestamp
- redacted request details (method, discovery-provided gateway base URL, path, query; Authorization: none)
- response HTTP status + latency
- safe response excerpt (no credentials/sensitive data)
- screenshot or demo timestamp reference

## Manual read-only gateway sanity check (optional)

With a connected GitHub connector discovered inside a Sprite, the documented gateway call is:

```bash
gateway=$(sprite-env connectors find github | jq -er 'select(.match == "connected") | .connector.gateway_base_url')
curl -sS "$gateway/repos/<owner>/<repo>/issues?state=open"
```

No `Authorization` header is added — the Sprites gateway authenticates the Sprite and attaches the stored provider credential. Orbit never stores that credential.
