from __future__ import annotations

import asyncio
import json
import time

from fastapi.testclient import TestClient

from agent.utils import json_dumps, utcnow_iso
from tests.helpers import (
    StubServer,
    create_project,
    make_settings,
    register_user,
    run_app,
    start_task,
    wait_task,
)


def test_cancellation_stops_future_steps_and_marks_inflight_cancelled(tmp_path):
    settings = make_settings(tmp_path)
    with run_app(settings) as (client, app):
        auth = register_user(client, email="cancel@example.com")
        project = create_project(client, auth, "Cancel Project")
        rt = app.state.rt

        async def slow_search(query, max_results=None):
            await asyncio.sleep(2.0)
            return {
                "query": query,
                "provider": "stub",
                "retrieved_at": utcnow_iso(),
                "sources": [
                    {
                        "id": "src_1",
                        "title": "Stub Robotics",
                        "url": "https://example.com/robot",
                        "domain": "example.com",
                        "snippet": "Stub robot company.",
                        "retrieved_at": utcnow_iso(),
                    }
                ],
            }

        rt.research.search = slow_search  # type: ignore[method-assign]
        task = start_task(
            client,
            auth,
            "Research robotics companies, compare products and pricing, create a sourced report and save it to my connected workspace.",
            project["id"],
        )
        # Wait until the slow research.search step is actually running.
        deadline = time.time() + 8
        detail = {}
        while time.time() < deadline:
            detail = client.get(f"/api/tasks/{task['id']}").json()
            running_steps = [s for s in detail["steps"] if s["status"] == "running"]
            if running_steps and running_steps[0]["tool_name"] == "research.search":
                break
            time.sleep(0.05)
        else:
            raise AssertionError(f"research.search never started: {detail.get('status')} {detail.get('steps')}")

        r = client.post(f"/api/tasks/{task['id']}/cancel", headers=auth["headers"])
        assert r.status_code == 200, r.text
        cancelled = r.json()
        assert cancelled["status"] == "cancelled"
        hist = client.get(f"/api/tasks/{task['id']}/events/history").json()["events"]
        cancel_ev = next(e for e in hist if e["event_type"] == "task.cancelled")
        # Pending steps are cancelled immediately.
        for step in cancelled["steps"]:
            if step["tool_name"] != "research.search" and step["status"] != "completed":
                assert step["status"] == "cancelled", step

        time.sleep(2.5)
        after = client.get(f"/api/tasks/{task['id']}").json()
        assert after["status"] == "cancelled"
        running_step = next(s for s in after["steps"] if s["tool_name"] == "research.search")
        assert running_step["status"] == "cancelled"
        completed_tools = [s["tool_name"] for s in after["steps"] if s["status"] == "completed"]
        assert completed_tools == ["memory.search", "project.get"]
        hist2 = client.get(f"/api/tasks/{task['id']}/events/history").json()["events"]
        post_cancel = [e for e in hist2 if e["seq"] > cancel_ev["seq"]]
        assert not any(e["event_type"] == "task.step.started" for e in post_cancel)
        assert not any(e["event_type"] == "task.tool.completed" for e in post_cancel)

        # Idempotent repeat cancel returns cancelled; completed task cannot be cancelled.
        assert client.post(f"/api/tasks/{task['id']}/cancel", headers=auth["headers"]).json()["status"] == "cancelled"
        t2 = start_task(
            client,
            auth,
            "Prepare a project status brief for Cancel Project and deliver a Markdown report",
            project["id"],
        )
        wait_task(client, t2["id"], timeout=15)
        r = client.post(f"/api/tasks/{t2['id']}/cancel", headers=auth["headers"])
        assert r.status_code == 409 and r.json()["code"] == "CONFLICT"


def _seed_running_report_task(rt, user_id, project_id, objective):
    task = rt.repo.create_task(user_id, objective, project_id)
    rt.repo.claim_task(task["id"], ["queued"], "planning", started_at=utcnow_iso())
    plan = {
        "objective": objective,
        "deliverable": {"type": "markdown_report", "title": "Project Status Brief"},
        "steps": [],
        "notes": [],
    }
    steps = [
        {
            "id": "step_01",
            "description": "Retrieve relevant durable memory",
            "tool": "memory.search",
            "arguments": {"query": "project status", "limit": 5},
            "expected_output": "memories",
            "depends_on": [],
            "risk": "read",
            "timeout_seconds": 20,
            "max_attempts": 2,
        },
        {
            "id": "step_02",
            "description": "Load project context",
            "tool": "project.get",
            "arguments": {"project_id": project_id},
            "expected_output": "project",
            "depends_on": [],
            "risk": "read",
            "timeout_seconds": 20,
            "max_attempts": 2,
        },
        {
            "id": "step_03",
            "description": "Generate report",
            "tool": "artifact.generate_report",
            "arguments": {"title": "Project Status Brief", "use_steps": ["step_01", "step_02"], "include_project_context": True},
            "expected_output": "artifact",
            "depends_on": ["step_01", "step_02"],
            "risk": "local_write",
            "timeout_seconds": 60,
            "max_attempts": 2,
        },
    ]
    ok = rt.repo.save_plan(
        task["id"],
        interpreted={"objective": objective, "deliverable": plan["deliverable"]},
        memory_context={"memories": [], "context_text": "No relevant memories found.", "count": 0},
        plan=plan,
        steps=steps,
    )
    assert ok
    rt.repo.update_task(task["id"], {"status": "running"})
    created = rt.repo.list_steps(task["id"])
    # Pretend step_01 completed before the crash (must not be repeated).
    rt.repo.update_step(
        created[0]["id"],
        {
            "status": "completed",
            "attempt_count": 1,
            "in_flight": 0,
            "result_json": json_dumps({"query": "project status", "memories": [], "count": 0}),
            "started_at": utcnow_iso(),
            "completed_at": utcnow_iso(),
        },
    )
    # Pretend step_02 was in flight when the process stopped.
    claimed = rt.repo.claim_step(task["id"], created[1]["id"], ["pending"])
    assert claimed and claimed["status"] == "running" and claimed["in_flight"] is True
    return task["id"], created


def test_restart_recovery_retries_safe_read_without_repeating_completed_steps(tmp_path):
    settings = make_settings(tmp_path)
    with run_app(settings) as (client, app):
        auth = register_user(client, email="recover@example.com")
        project = create_project(client, auth, "Recovery Project")
        rt = app.state.rt

        async def no_dispatch():
            return None

        rt.worker._dispatch = no_dispatch  # type: ignore[method-assign]
        task_id, _ = _seed_running_report_task(
            rt,
            auth["user"]["id"],
            project["id"],
            "Prepare a project status brief for Recovery Project and deliver a Markdown report",
        )

    # New process: startup recovery detects the interrupted read step and resumes.
    with run_app(settings) as (client2, app2):
        login = client2.post("/api/auth/login", json={"email": "recover@example.com", "password": "password123"})
        assert login.status_code == 200
        headers = {"X-CSRF-Token": login.json()["csrf_token"]}
        done = wait_task(client2, task_id, timeout=20)
        assert done["status"] == "completed", done.get("error_message")
        steps = done["steps"]
        assert [s["tool_name"] for s in steps] == ["memory.search", "project.get", "artifact.generate_report"]
        assert all(s["status"] == "completed" for s in steps)
        assert steps[0]["attempt_count"] == 1  # completed step was never repeated
        assert steps[1]["attempt_count"] == 2  # interrupted safe read was retried once
        assert len(done["artifacts"]) == 1
        events = client2.get(f"/api/tasks/{task_id}/events/history").json()["events"]
        types = [e["event_type"] for e in events]
        assert "task.recovery.detected" in types and "task.recovery.resumed" in types
        detected = next(e for e in events if e["event_type"] == "task.recovery.detected")
        assert detected["payload"]["action"] == "retry_safe_step"
        started_keys = [e["payload"]["key"] for e in events if e["event_type"] == "task.step.started"]
        assert started_keys == ["step_02", "step_03"]
        # Workspace actions after restart still work.
        assert client2.post("/api/memory", json={"content": "Recovered cleanly after restart."}, headers=headers).status_code == 201


def test_restart_recovery_blocks_ambiguous_external_write_for_review(tmp_path):
    with StubServer() as stub:
        posted: list[dict] = []

        def issue_post(req):
            body = json.loads(req["body"])
            posted.append({"body": body, "headers": req["headers"]})
            return 201, {"Content-Type": "application/json"}, json.dumps(
                {"number": 77, "html_url": "https://github.com/acme/robot/issues/77", "title": body["title"], "state": "open"}
            )

        stub.route("GET", "/gateway/list", {
            "connections": [
                {
                    "id": "conn_gh",
                    "provider": "github",
                    "name": "github",
                    "gateway_base_url": stub.base_url + "/gateway/github/conn_gh",
                    "usage_snippet": "GET <gateway>/repos/{owner}/{repo}",
                }
            ],
            "restricted": [],
            "available": [],
        })
        stub.route("GET", "/gateway/github/conn_gh/repos/acme/robot", {"full_name": "acme/robot"})
        stub.route("POST", "/gateway/github/conn_gh/repos/acme/robot/issues", issue_post)
        settings = make_settings(
            tmp_path,
            connector_list_url=stub.base_url + "/gateway/list",
            tool_timeout_seconds=20,
        )
        task_ids: list[str] = []
        with run_app(settings) as (client, app):
            auth = register_user(client, email="recovery-write@example.com")
            rt = app.state.rt

            async def no_dispatch():
                return None

            rt.worker._dispatch = no_dispatch  # type: ignore[method-assign]
            for idx in range(2):
                title = f"Crash recovery issue {idx}"
                objective = f"Open a GitHub issue in acme/robot titled '{title}' about recovery"
                task = rt.repo.create_task(auth["user"]["id"], objective)
                rt.repo.claim_task(task["id"], ["queued"], "planning", started_at=utcnow_iso())
                args = {
                    "owner": "acme",
                    "repo": "robot",
                    "title": title,
                    "body": "Recovered in-flight write review test.",
                }
                plan = {
                    "objective": objective,
                    "deliverable": {"type": "github_issue", "title": "GitHub Issue"},
                    "steps": [],
                    "notes": [],
                }
                steps = [
                    {
                        "id": "step_01",
                        "description": "Retrieve relevant memory",
                        "tool": "memory.search",
                        "arguments": {"query": "github issue", "limit": 5},
                        "expected_output": "memories",
                        "depends_on": [],
                        "risk": "read",
                        "timeout_seconds": 20,
                        "max_attempts": 2,
                    },
                    {
                        "id": "step_02",
                        "description": f"Open GitHub issue in acme/robot (requires approval)",
                        "tool": "github.create_issue",
                        "arguments": args,
                        "expected_output": "issue",
                        "depends_on": [],
                        "risk": "external_write",
                        "timeout_seconds": 45,
                        "max_attempts": 1,
                    },
                ]
                assert rt.repo.save_plan(
                    task["id"],
                    interpreted={"objective": objective},
                    memory_context={"memories": [], "count": 0, "context_text": ""},
                    plan=plan,
                    steps=steps,
                )
                rt.repo.update_task(task["id"], {"status": "running"})
                st = rt.repo.list_steps(task["id"])
                rt.repo.update_step(
                    st[0]["id"],
                    {"status": "completed", "attempt_count": 1, "result_json": json_dumps({"count": 0, "memories": []}), "started_at": utcnow_iso(), "completed_at": utcnow_iso()},
                )
                claimed = rt.repo.claim_step(task["id"], st[1]["id"], ["pending"])
                assert claimed and claimed["in_flight"]
                task_ids.append(task["id"])

        # Restart: neither in-flight external write is blindly retried.
        with run_app(settings) as (client2, app2):
            login = client2.post("/api/auth/login", json={"email": "recovery-write@example.com", "password": "password123"})
            headers = {"X-CSRF-Token": login.json()["csrf_token"]}
            details = []
            for tid in task_ids:
                d = wait_task(client2, tid, timeout=8, until=lambda x: x["status"] == "awaiting_approval")
                assert d["status"] == "awaiting_approval"
                step2 = next(s for s in d["steps"] if s["key"] == "step_02")
                assert step2["status"] == "awaiting_approval" and step2["attempt_count"] == 1
                pending = [a for a in d["approvals"] if a["status"] == "pending"]
                assert len(pending) == 1 and "Recovery review" in pending[0]["action_summary"]
                assert "acme/robot" in pending[0]["action_summary"]
                evs = client2.get(f"/api/tasks/{tid}/events/history").json()["events"]
                detected = [e for e in evs if e["event_type"] == "task.recovery.detected"]
                assert detected and detected[0]["payload"]["action"] == "blocked_external_write_for_review"
                details.append((d, pending[0]))
            time.sleep(1.0)
            assert posted == [], "External write must not execute before explicit approval"

            # Reject the second task's recovery action -> APPROVAL_REJECTED, no write.
            d2, ap2 = details[1]
            r = client2.post(f"/api/tasks/{d2['id']}/reject", json={"reason": "Do not retry"}, headers=headers)
            assert r.status_code == 200
            rejected = r.json()
            assert rejected["status"] == "failed" and rejected["error_code"] == "APPROVAL_REJECTED"
            time.sleep(0.5)
            assert posted == []

            # Approve the first -> executes exactly once and completes.
            d1, ap1 = details[0]
            r = client2.post(f"/api/tasks/{d1['id']}/approve", json={"approval_id": ap1["id"]}, headers=headers)
            assert r.status_code == 200, r.text
            done = wait_task(client2, d1["id"], timeout=15)
            assert done["status"] == "completed", done.get("error_message")
            time.sleep(0.6)
            assert len(posted) == 1
            assert posted[0]["body"]["title"] == "Crash recovery issue 0"
            assert "authorization" not in posted[0]["headers"]
            step2_done = next(s for s in done["steps"] if s["key"] == "step_02")
            assert step2_done["status"] == "completed" and step2_done["attempt_count"] == 2
            assert step2_done["result"]["issue_number"] == 77
            assert "opened github issue #77" in done["result_summary"].lower()
