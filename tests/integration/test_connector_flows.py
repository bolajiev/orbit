from __future__ import annotations

import json
import time

from tests.helpers import (
    StubServer,
    create_project,
    make_settings,
    register_user,
    run_app,
    start_task,
    wait_task,
)


def _gateway_stub() -> StubServer:
    stub = StubServer().start()
    posted_issues: list[dict] = []
    posted_box: list[dict] = []

    stub.routes[("GET", "/gateway/list")] = lambda req: (
        200,
        {"Content-Type": "application/json"},
        json.dumps(
            {
                "connections": [
                    {
                        "id": "conn_gh",
                        "provider": "github",
                        "name": "github",
                        "gateway_base_url": stub.base_url + "/gateway/github/conn_gh",
                        "usage_snippet": "GET <gateway>/repos/{owner}/{repo}/issues",
                        "scopes": ["public_repo"],
                        "access_token": "should-never-appear-github-token",
                    },
                    {
                        "id": "conn_box",
                        "provider": "box",
                        "name": "box",
                        "gateway_base_url": stub.base_url + "/gateway/box/conn_box",
                        "usage_snippet": "GET <gateway>/2.0/folders/0/items",
                        "scopes": ["read_write"],
                    },
                ],
                "restricted": [
                    {
                        "id": "conn_or",
                        "provider": "openrouter",
                        "name": "openrouter",
                        "access_reason": "Policy does not grant this Sprite access.",
                    }
                ],
                "available": [
                    {"provider": "slack", "name": "slack", "setup_url": "https://fly.io/app/connectors"}
                ],
            }
        ).encode(),
    )

    def repo_get(req):
        return {
            "full_name": "acme/robot",
            "description": "Robot firmware and fleet control",
            "html_url": "https://github.com/acme/robot",
            "default_branch": "main",
            "language": "Python",
            "stargazers_count": 42,
            "open_issues_count": 2,
            "pushed_at": "2026-12-20T10:00:00Z",
        }

    def issues_get(req):
        return [
            {"number": 12, "title": "Improve sensor calibration", "state": "open", "html_url": "https://github.com/acme/robot/issues/12", "updated_at": "2026-12-19T10:00:00Z", "user": {"login": "alice"}},
            {"number": 11, "title": "Upgrade firmware CI", "state": "open", "html_url": "https://github.com/acme/robot/pull/11", "pull_request": {"url": "x"}, "updated_at": "2026-12-18T10:00:00Z", "user": {"login": "bob"}},
        ]

    def issue_post(req):
        body = json.loads(req["body"])
        posted_issues.append({"body": body, "headers": req["headers"]})
        return 201, {"Content-Type": "application/json"}, json.dumps(
            {"number": 17, "html_url": "https://github.com/acme/robot/issues/17", "title": body["title"], "state": "open"}
        ).encode()

    def box_items_get(req):
        return {"entries": [{"id": "f1", "name": "Reports", "type": "folder"}], "total_count": 1}

    def box_upload_post(req):
        posted_box.append({"body": req["body"], "headers": req["headers"], "raw": req["raw_path"]})
        return 201, {"Content-Type": "application/json"}, json.dumps(
            {"entries": [{"id": "boxfile_123", "name": "report.md", "type": "file"}]}
        ).encode()

    def rate_limit_get(req):
        return {"resources": {"core": {"limit": 5000, "remaining": 4999}}, "rate": {"limit": 5000, "remaining": 4999}}

    stub.routes[("GET", "/gateway/github/conn_gh/repos/acme/robot")] = repo_get
    stub.routes[("GET", "/gateway/github/conn_gh/repos/acme/robot/issues")] = issues_get
    stub.routes[("POST", "/gateway/github/conn_gh/repos/acme/robot/issues")] = issue_post
    stub.routes[("GET", "/gateway/github/conn_gh/rate_limit")] = rate_limit_get
    stub.routes[("GET", "/gateway/box/conn_box/2.0/folders/0/items")] = box_items_get
    stub.routes[("POST", "/gateway/box/conn_box/2.0/files/content")] = box_upload_post

    stub.posted_issues = posted_issues  # type: ignore[attr-defined]
    stub.posted_box = posted_box  # type: ignore[attr-defined]
    return stub


def test_integration_status_and_read_only_tests(tmp_path):
    with _gateway_stub() as stub:
        settings = make_settings(tmp_path, connector_list_url=stub.base_url + "/gateway/list")
        with run_app(settings) as (client, app):
            auth = register_user(client, email="integrations@example.com")
            r = client.get("/api/integrations")
            assert r.status_code == 200
            data = r.json()
            assert data["mode"] == "sprites_gateway"
            assert {c["name"] for c in data["connections"]} == {"github", "box"}
            assert [c["name"] for c in data["restricted"]] == ["openrouter"]
            assert [c["name"] for c in data["available"]] == ["slack"]
            assert "gateway_base_url" in data["connections"][0]
            dumped = json.dumps(data)
            assert "should-never-appear-github-token" not in dumped
            assert "should-never-appear" not in dumped

            # Test GitHub read-only connector operation -> real HTTP through discovered gateway.
            r = client.post("/api/integrations/github/test", headers=auth["headers"])
            assert r.status_code == 200, r.text
            res = r.json()
            assert res["status"] == "ok" and res["upstream_status"] == 200
            assert "rate_limit" in res["response_shape"]
            rate_reqs = stub.requests_for("GET", "/gateway/github/conn_gh/rate_limit")
            assert len(rate_reqs) == 1
            assert "authorization" not in rate_reqs[0]["headers"]
            assert "cookie" not in rate_reqs[0]["headers"]

            # Test Box read-only operation.
            r = client.post("/api/integrations/box/test", headers=auth["headers"])
            assert r.status_code == 200 and r.json()["status"] == "ok"
            box_reqs = stub.requests_for("GET", "/gateway/box/conn_box/2.0/folders/0/items")
            assert len(box_reqs) == 1 and box_reqs[0]["query"]["limit"] == "1"

            # Restricted connector -> controlled permission error, recorded as failed check.
            r = client.post("/api/integrations/openrouter/test", headers=auth["headers"])
            assert r.status_code == 403
            err = r.json()
            assert err["code"] == "CONNECTOR_PERMISSION_DENIED" and err["retryable"] is False

            # Missing provider -> truthful connector unavailable error, recorded.
            r = client.post("/api/integrations/slack/test", headers=auth["headers"])
            assert r.status_code == 503
            assert r.json()["code"] == "CONNECTOR_UNAVAILABLE"

            # Last successful test is visible on the integrations page data.
            r = client.get("/api/integrations")
            checks = r.json()["last_checks"]
            assert checks["github"]["status"] == "ok" and checks["github"]["upstream_status"] == 200
            assert checks["box"]["status"] == "ok"
            assert checks["openrouter"]["status"] == "error"
            assert checks["slack"]["status"] == "error"
            # Never leak gateway credentials or internal secrets into checks/status.
            assert settings.session_secret not in json.dumps(r.json())


def test_github_read_task_through_connector_gateway(tmp_path):
    with _gateway_stub() as stub:
        settings = make_settings(tmp_path, connector_list_url=stub.base_url + "/gateway/list")
        with run_app(settings) as (client, app):
            auth = register_user(client, email="gh-read@example.com")
            task = start_task(client, auth, "Summarize current GitHub repository activity for acme/robot")
            done = wait_task(client, task["id"], timeout=15)
            assert done["status"] == "completed", done.get("error_message")
            gh_step = next(s for s in done["steps"] if s["tool_name"] == "github.get_repo_activity")
            assert gh_step["status"] == "completed"
            result = gh_step["result"]
            assert result["connector"] == "github" and result["source"] == "sprites_connector_gateway"
            assert result["repository"] == "acme/robot"
            assert result["repo"]["stars"] == 42 and result["upstream_status"] == 200
            assert len(result["issues"]) == 2 and result["issues"][1]["is_pull_request"] is True
            assert "read GitHub repository acme/robot" in done["result_summary"]

            events = client.get(f"/api/tasks/{task['id']}/events/history").json()["events"]
            tool_done = [
                e for e in events
                if e["event_type"] == "task.tool.completed" and e["payload"].get("tool") == "github.get_repo_activity"
            ]
            assert tool_done
            payload = tool_done[0]["payload"]
            assert payload["connector"] == "github" and payload["upstream_status"] == 200
            assert payload["request"] == {"method": "GET", "path": "/repos/acme/robot"}
            # Requests from gateway carry no provider credential headers.
            for req in stub.requests:
                assert "authorization" not in req["headers"]
                assert "cookie" not in req["headers"]
                assert req["headers"].get("user-agent") == "Orbit/1.0"


def test_github_issue_external_write_requires_bound_approval_and_can_be_rejected(tmp_path):
    with _gateway_stub() as stub:
        settings = make_settings(tmp_path, connector_list_url=stub.base_url + "/gateway/list")
        with run_app(settings) as (client, app):
            auth = register_user(client, email="gh-write@example.com")
            objective = "Open a GitHub issue in acme/robot titled 'Connector smoke test' about the connector proof run"
            task = start_task(client, auth, objective)
            d = wait_task(client, task["id"], timeout=10, until=lambda x: x["status"] == "awaiting_approval")
            assert d["status"] == "awaiting_approval"
            pending = [a for a in d["approvals"] if a["status"] == "pending"]
            assert len(pending) == 1
            approval = pending[0]
            assert "Open a GitHub issue in acme/robot" in approval["action_summary"]
            assert "Connector smoke test" in approval["action_summary"]
            assert approval["target"] == "github:acme/robot"
            issue_step = next(s for s in d["steps"] if s["tool_name"] == "github.create_issue")
            assert issue_step["status"] == "awaiting_approval" and issue_step["risk"] == "external_write"
            assert stub.posted_issues == []
            events = client.get(f"/api/tasks/{task['id']}/events/history").json()["events"]
            assert any(e["event_type"] == "task.approval.required" for e in events)
            assert not any(e["event_type"] == "task.tool.called" and e["payload"].get("tool") == "github.create_issue" for e in events)

            # Changing the proposed arguments invalidates the approval binding.
            rt = app.state.rt
            step_id = issue_step["id"]
            changed_args = {
                "owner": "acme",
                "repo": "robot",
                "title": "Changed title after approval request",
                "body": "Changed body",
            }
            rt.repo.update_step(step_id, {"arguments_json": json.dumps(changed_args)})
            r = client.post(f"/api/tasks/{task['id']}/approve", json={"approval_id": approval["id"]}, headers=auth["headers"])
            assert r.status_code == 409
            err = r.json()
            assert err["code"] == "APPROVAL_REQUIRED"
            d2 = client.get(f"/api/tasks/{task['id']}").json()
            assert d2["status"] == "awaiting_approval"
            assert stub.posted_issues == []
            old = next(a for a in d2["approvals"] if a["id"] == approval["id"])
            assert old["status"] == "superseded"
            new_pending = [a for a in d2["approvals"] if a["status"] == "pending"]
            assert len(new_pending) == 1
            assert "Changed title after approval request" in new_pending[0]["action_summary"]
            # A second approval event was emitted for the fresh bound action.
            events2 = client.get(f"/api/tasks/{task['id']}/events/history").json()["events"]
            assert len([e for e in events2 if e["event_type"] == "task.approval.required"]) == 2

            # Approving the fresh bound action executes exactly once.
            r = client.post(
                f"/api/tasks/{task['id']}/approve",
                json={"approval_id": new_pending[0]["id"], "note": "Verified"},
                headers=auth["headers"],
            )
            assert r.status_code == 200, r.text
            done = wait_task(client, task["id"], timeout=15)
            assert done["status"] == "completed", done.get("error_message")
            time.sleep(0.3)
            assert len(stub.posted_issues) == 1
            posted = stub.posted_issues[0]
            assert posted["body"]["title"] == "Changed title after approval request"
            assert posted["headers"].get("authorization") is None
            assert posted["headers"].get("content-type") == "application/json"
            issue_step_done = next(s for s in done["steps"] if s["key"] == issue_step["key"])
            assert issue_step_done["status"] == "completed"
            assert issue_step_done["result"]["issue_number"] == 17
            assert issue_step_done["result"]["upstream_status"] == 201
            assert "opened github issue #17" in done["result_summary"].lower()
            events3 = client.get(f"/api/tasks/{task['id']}/events/history").json()["events"]
            assert any(e["event_type"] == "task.approval.resolved" and e["payload"]["decision"] == "approved" for e in events3)

            # Rejection flow: no external write, task fails with APPROVAL_REJECTED.
            task_rej = start_task(
                client,
                auth,
                "Open a GitHub issue in acme/robot titled 'Should be rejected' about the connector proof run",
            )
            d_rej = wait_task(client, task_rej["id"], timeout=10, until=lambda x: x["status"] == "awaiting_approval")
            assert d_rej["status"] == "awaiting_approval"
            r = client.post(
                f"/api/tasks/{task_rej['id']}/reject",
                json={"reason": "Not needed right now"},
                headers=auth["headers"],
            )
            assert r.status_code == 200
            rejected = r.json()
            assert rejected["status"] == "failed" and rejected["error_code"] == "APPROVAL_REJECTED"
            assert len(stub.posted_issues) == 1
            rejected_step = next(s for s in rejected["steps"] if s["tool_name"] == "github.create_issue")
            assert rejected_step["status"] == "failed" and rejected_step["error_code"] == "APPROVAL_REJECTED"
            events_rej = client.get(f"/api/tasks/{task_rej['id']}/events/history").json()["events"]
            assert any(e["event_type"] == "task.approval.resolved" and e["payload"]["decision"] == "rejected" for e in events_rej)
            assert any(e["event_type"] == "task.failed" and e["payload"]["code"] == "APPROVAL_REJECTED" for e in events_rej)


def test_box_upload_external_write_approval_and_verification(tmp_path):
    with _gateway_stub() as stub:
        settings = make_settings(tmp_path, connector_list_url=stub.base_url + "/gateway/list")
        with run_app(settings) as (client, app):
            auth = register_user(client, email="box@example.com")
            project = create_project(client, auth, "Box Workspace", "Reports for the Box workspace")
            task = start_task(
                client,
                auth,
                "Create a report on our project status and upload it to Box",
                project["id"],
            )
            d = wait_task(client, task["id"], timeout=10, until=lambda x: x["status"] == "awaiting_approval")
            assert d["status"] == "awaiting_approval"
            tools = [s["tool_name"] for s in d["steps"]]
            assert tools == ["memory.search", "project.get", "artifact.generate_report", "box.upload_report"]
            report_step = next(s for s in d["steps"] if s["tool_name"] == "artifact.generate_report")
            assert report_step["status"] == "completed"
            artifact_id = report_step["result"]["artifact_id"]
            filename = report_step["result"]["filename"]
            box_step = next(s for s in d["steps"] if s["tool_name"] == "box.upload_report")
            assert box_step["status"] == "awaiting_approval"
            approval = next(a for a in d["approvals"] if a["status"] == "pending")
            assert "Upload report" in approval["action_summary"] and filename in approval["action_summary"]
            assert approval["target"] == "box:folder:0"
            assert stub.posted_box == []

            r = client.post(
                f"/api/tasks/{task['id']}/approve",
                json={"approval_id": approval["id"]},
                headers=auth["headers"],
            )
            assert r.status_code == 200, r.text
            done = wait_task(client, task["id"], timeout=15)
            assert done["status"] == "completed", done.get("error_message")
            time.sleep(0.3)
            assert len(stub.posted_box) == 1
            upload = stub.posted_box[0]
            assert upload["headers"].get("authorization") is None
            assert upload["headers"].get("content-type", "").startswith("multipart/form-data")
            raw = upload["body"]
            assert b'name="attributes"' in raw
            assert filename.encode() in raw
            assert b'"parent"' in raw and b'"id":"0"' in raw or b'"id": "0"' in raw
            assert b'name="file"' in raw
            assert b"# " in raw  # generated Markdown content was uploaded
            box_done = next(s for s in done["steps"] if s["tool_name"] == "box.upload_report")
            assert box_done["status"] == "completed" and box_done["attempt_count"] == 1
            assert box_done["result"]["box_file_id"] == "boxfile_123"
            assert box_done["result"]["upstream_status"] == 201
            assert "uploaded report" in done["result_summary"]
            assert done["artifacts"] and done["artifacts"][0]["id"] == artifact_id
            events = client.get(f"/api/tasks/{task['id']}/events/history").json()["events"]
            completed = [e for e in events if e["event_type"] == "task.tool.completed" and e["payload"].get("tool") == "box.upload_report"]
            assert completed and completed[0]["payload"]["connector"] == "box" and completed[0]["payload"]["upstream_status"] == 201
