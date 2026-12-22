from __future__ import annotations

import json

from tests.helpers import (
    StubServer,
    create_project,
    make_settings,
    register_user,
    run_app,
    start_task,
    wait_task,
)


def _valid_plan(project_id: str) -> dict:
    return {
        "objective": "Prepare a project status brief for the Orbit MVP and deliver a Markdown report",
        "deliverable": {"type": "markdown_report", "title": "Orbit MVP Status Brief"},
        "steps": [
            {
                "id": "step_01",
                "description": "Retrieve relevant durable memory",
                "tool": "memory.search",
                "arguments": {"query": "Orbit MVP status", "limit": 5},
                "expected_output": "Relevant memories",
                "depends_on": [],
                "risk": "read",
                "max_attempts": 2,
                "timeout_seconds": 20,
            },
            {
                "id": "step_02",
                "description": "Load project context",
                "tool": "project.get",
                "arguments": {"project_id": project_id},
                "expected_output": "Project context",
                "depends_on": [],
                "risk": "read",
                "max_attempts": 2,
                "timeout_seconds": 20,
            },
            {
                "id": "step_03",
                "description": "Generate the status brief deliverable",
                "tool": "artifact.generate_report",
                "arguments": {
                    "title": "Orbit MVP Status Brief",
                    "use_steps": ["step_01", "step_02"],
                    "memory_query": "Orbit MVP status",
                    "include_project_context": True,
                },
                "expected_output": "Markdown artifact",
                "depends_on": ["step_01", "step_02"],
                "risk": "local_write",
                "max_attempts": 2,
                "timeout_seconds": 60,
            },
        ],
        "notes": ["Planned by test model."],
    }


TEST_MODEL_KEY = "test-" + "dummy-" + "llm-token"


def _llm_reply(content_obj: dict, prompt_tokens: int = 120, completion_tokens: int = 80) -> dict:
    return {
        "choices": [
            {"message": {"content": json.dumps(content_obj)}, "finish_reason": "stop"}
        ],
        "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens},
    }


def test_llm_planner_success_records_usage_and_redacts_key(tmp_path):
    with StubServer() as stub:
        holder: dict = {"project_id": ""}
        requests: list[dict] = []

        def model_handler(req):
            payload = json.loads(req["body"])
            requests.append({"payload": payload, "headers": req["headers"]})
            return _llm_reply(_valid_plan(holder["project_id"]))

        stub.route("POST", "/v1/chat/completions", model_handler)
        settings = make_settings(
            tmp_path,
            model_base_url=stub.base_url + "/v1",
            model_name="stub-model",
            model_api_key=TEST_MODEL_KEY,
            planner_mode="llm",
            model_input_cost_per_mtok=1.0,
            model_output_cost_per_mtok=2.0,
        )
        with run_app(settings) as (client, app):
            auth = register_user(client, email="llm@example.com")
            project = create_project(client, auth, "Orbit MVP", "AI operating agent")
            holder["project_id"] = project["id"]
            task = start_task(
                client,
                auth,
                "Prepare a project status brief for the Orbit MVP and deliver a Markdown report",
                project["id"],
            )
            done = wait_task(client, task["id"], timeout=15)
            assert done["status"] == "completed", done.get("error_message")
            assert done["plan"]["deliverable"]["title"] == "Orbit MVP Status Brief"
            assert done["plan"]["notes"] == ["Planned by test model."]
            assert [s["tool_name"] for s in done["steps"]] == [
                "memory.search",
                "project.get",
                "artifact.generate_report",
            ]
            assert done["artifacts"] and done["artifacts"][0]["size_bytes"] > 200
            assert len(requests) == 1
            sent = requests[0]["payload"]
            assert sent["model"] == "stub-model"
            assert sent["messages"][0]["role"] == "system"
            assert "tool_catalog" in sent["messages"][1]["content"]
            assert sent["response_format"]["type"] == "json_schema"
            assert requests[0]["headers"].get("authorization", "") == "Bearer " + TEST_MODEL_KEY
            usage = done["usage"]
            assert usage["input_tokens"] == 120 and usage["output_tokens"] == 80
            expected_cost = 120 / 1_000_000 * 1.0 + 80 / 1_000_000 * 2.0
            assert abs(usage["estimated_cost"] - expected_cost) < 1e-9
            # Key never persisted in task events/detail or artifacts.
            detail_text = json.dumps(done)
            hist_text = json.dumps(client.get(f"/api/tasks/{task['id']}/events/history").json())
            assert TEST_MODEL_KEY not in detail_text and TEST_MODEL_KEY not in hist_text


def test_llm_planner_requests_one_bounded_correction(tmp_path):
    with StubServer() as stub:
        holder: dict = {"project_id": "", "calls": 0}
        prompts: list[str] = []

        def model_handler(req):
            payload = json.loads(req["body"])
            holder["calls"] += 1
            prompts.append(payload["messages"][-1]["content"])
            if holder["calls"] == 1:
                bad = _valid_plan(holder["project_id"])
                bad["steps"][0]["tool"] = "invented.magic_tool"
                return _llm_reply(bad)
            return _llm_reply(_valid_plan(holder["project_id"]))

        stub.route("POST", "/v1/chat/completions", model_handler)
        settings = make_settings(
            tmp_path,
            model_base_url=stub.base_url + "/v1",
            model_name="stub-model",
            planner_mode="llm",
        )
        with run_app(settings) as (client, app):
            auth = register_user(client, email="llm-fix@example.com")
            project = create_project(client, auth, "Orbit MVP")
            holder["project_id"] = project["id"]
            task = start_task(client, auth, "Prepare a project status brief for the Orbit MVP and deliver a Markdown report", project["id"])
            done = wait_task(client, task["id"], timeout=15)
            assert done["status"] == "completed", done.get("error_message")
            assert holder["calls"] == 2
            assert "failed validation" in prompts[1]
            assert "not registered" in prompts[1]
            usage = done["usage"]
            assert usage["input_tokens"] == 240 and usage["output_tokens"] == 160
            events = client.get(f"/api/tasks/{task['id']}/events/history").json()["events"]
            assert len([e for e in events if e["event_type"] == "task.plan.created"]) == 1


def test_llm_planner_fails_closed_after_invalid_correction(tmp_path):
    with StubServer() as stub:
        calls = {"n": 0}

        def model_handler(req):
            calls["n"] += 1
            bad = _valid_plan("prj_x")
            bad["steps"][0]["tool"] = "invented.magic_tool"
            return _llm_reply(bad)

        stub.route("POST", "/v1/chat/completions", model_handler)
        settings = make_settings(
            tmp_path,
            model_base_url=stub.base_url + "/v1",
            model_name="stub-model",
            planner_mode="llm",
        )
        with run_app(settings) as (client, app):
            auth = register_user(client, email="llm-fail@example.com")
            task = start_task(client, auth, "Prepare a brief and deliver a report")
            failed = wait_task(client, task["id"], timeout=15)
            assert failed["status"] == "failed"
            assert failed["error_code"] == "MODEL_INVALID_OUTPUT"
            assert "invalid plan" in failed["error_message"].lower()
            assert failed["steps"] == []
            events = client.get(f"/api/tasks/{task['id']}/events/history").json()["events"]
            types = [e["event_type"] for e in events]
            assert "task.plan.created" not in types
            assert "task.step.started" not in types
            assert types[-1] == "task.failed"
            assert calls["n"] == 2  # initial + exactly one bounded correction
