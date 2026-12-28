from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from agent.core.intent import derive_title, detect_schedule, requested_item_count
from agent.core.planner import Planner
from agent.core.policy import PolicyEngine
from agent.database.db import Database
from agent.database.repository import Repository
from agent.errors import ErrorCode, OrbitError
from agent.tools.registry import ToolRegistry, ToolSpec, build_registry
from agent.tools.schemas import MemorySearchArgs
from tests.helpers import make_settings


def _setup(tmp_path, **setting_overrides):
    settings = make_settings(tmp_path, **setting_overrides)
    db = Database(settings.db_path)
    repo = Repository(db)
    user = repo.create_user("p@example.com", "h", "P")
    registry = build_registry()
    return settings, db, repo, user, registry


def _task(repo, user, objective, project_id=None):
    t = repo.create_task(user["id"], objective, project_id)
    return repo.claim_task(t["id"], ["queued"], "planning") or t


def test_policy_rejects_unknown_disabled_destructive_and_bad_args(tmp_path):
    settings, db, repo, user, registry = _setup(tmp_path)
    policy = PolicyEngine(registry, repo, settings)
    task = _task(repo, user, "Policy test objective")
    step = {"id": "stp_1", "key": "step_01", "tool_name": "memory.search", "arguments": {"query": "hi"}}

    with pytest.raises(OrbitError) as exc:
        policy.evaluate_step(tool_name="invented.tool", raw_args={}, prior_results={}, task=task, step=step)
    assert exc.value.code == ErrorCode.TOOL_NOT_FOUND

    with pytest.raises(OrbitError) as exc:
        policy.evaluate_step(tool_name="memory.search", raw_args={"query": "x", "evil": 1}, prior_results={}, task=task, step=step)
    assert exc.value.code == ErrorCode.TOOL_ARGUMENT_INVALID

    registry.register(
        ToolSpec(
            name="danger.wipe",
            description="destructive test tool",
            args_model=MemorySearchArgs,
            handler=None,  # type: ignore[arg-type]
            risk="destructive",
            category="test",
        )
    )
    with pytest.raises(OrbitError) as exc:
        policy.evaluate_step(
            tool_name="danger.wipe",
            raw_args={"query": "wipe"},
            prior_results={},
            task=task,
            step=step,
        )
    assert exc.value.code == ErrorCode.POLICY_DENIED
    db.close()


def test_policy_external_write_requires_bound_matching_approval(tmp_path):
    settings, db, repo, user, registry = _setup(tmp_path)
    policy = PolicyEngine(registry, repo, settings)
    task = _task(repo, user, "Open issue")
    args = {"owner": "acme", "repo": "robot", "title": "Bug report", "body": "Details"}
    step = {"id": "stp_1", "key": "step_01", "tool_name": "github.create_issue", "arguments": args}
    d1 = policy.evaluate_step(tool_name="github.create_issue", raw_args=args, prior_results={}, task=task, step=step)
    assert d1.requires_approval and not d1.approval_satisfied
    assert d1.action_summary.startswith("Open a GitHub issue in acme/robot")
    approval = {"status": "approved", "action_hash": d1.action_hash, "step_id": "stp_1"}
    d2 = policy.evaluate_step(tool_name="github.create_issue", raw_args=args, prior_results={}, task=task, step=step, approval=approval)
    assert d2.approval_satisfied
    # Any argument change changes the binding hash.
    changed = dict(args, title="Different title")
    d3 = policy.evaluate_step(tool_name="github.create_issue", raw_args=changed, prior_results={}, task=task, step=step)
    assert d3.action_hash != d1.action_hash
    approval_changed = {"status": "approved", "action_hash": d1.action_hash, "step_id": "stp_1"}
    d4 = policy.evaluate_step(tool_name="github.create_issue", raw_args=changed, prior_results={}, task=task, step=step, approval=approval_changed)
    assert not d4.approval_satisfied
    db.close()


def test_policy_enforces_task_budget(tmp_path):
    settings, db, repo, user, registry = _setup(tmp_path, max_model_tokens_per_task=100)
    policy = PolicyEngine(registry, repo, settings)
    task = _task(repo, user, "Budget")
    repo.add_usage_record(task["id"], user["id"], "stub", "m", 80, 30, 0.01)
    step = {"id": "stp_1", "key": "step_01", "tool_name": "memory.search"}
    with pytest.raises(OrbitError) as exc:
        policy.evaluate_step(tool_name="memory.search", raw_args={"query": "hi"}, prior_results={}, task=task, step=step)
    assert exc.value.code == ErrorCode.TASK_LIMIT_REACHED
    db.close()


def test_planner_validates_schema_tools_args_dependencies_and_limits(tmp_path):
    settings, db, repo, user, registry = _setup(tmp_path, max_steps=3)
    planner = Planner(settings=settings, registry=registry, connector_discovery=None, model_client=None)

    def plan(steps):
        return {
            "objective": "Validate plan",
            "deliverable": {"type": "markdown_report", "title": "Test Report"},
            "steps": steps,
            "notes": [],
        }

    def mem(step_id="step_01", deps=None):
        return {
            "id": step_id,
            "description": "Recall memories",
            "tool": "memory.search",
            "arguments": {"query": "robotics"},
            "expected_output": "memories",
            "depends_on": deps or [],
        }

    # Unknown tool
    norm, errors = planner.validate_plan_data(plan([dict(mem(), tool="totally.invented")]))
    assert norm is None and any("not registered" in e for e in errors)

    # Bad args
    bad = mem()
    bad["arguments"] = {"query": "x"}  # too short
    norm, errors = planner.validate_plan_data(plan([bad]))
    assert norm is None and any("Invalid arguments" in e for e in errors)

    # Too many steps
    norm, errors = planner.validate_plan_data(
        plan([mem(f"step_{i:02d}") for i in range(1, 5)])
    )
    assert norm is None and any("maximum is 3" in e for e in errors)

    # Forward / unknown dependency
    norm, errors = planner.validate_plan_data(plan([mem("step_01", ["step_02"]), mem("step_02")]))
    assert norm is None and any("earlier step" in e for e in errors)

    # Reference to wrong step type for artifact use_steps
    report = {
        "id": "step_02",
        "description": "Generate report",
        "tool": "artifact.generate_report",
        "arguments": {"title": "Report", "use_steps": ["step_01"]},
        "expected_output": "artifact",
        "depends_on": ["step_01"],
    }
    # memory.search is allowed for artifact.generate_report, so this is valid
    norm, errors = planner.validate_plan_data(plan([mem(), report]))
    assert errors == [] and norm is not None

    fetch_after_report = {
        "id": "step_03",
        "description": "Fetch",
        "tool": "research.fetch",
        "arguments": {"use_step": "step_01"},
        "expected_output": "docs",
        "depends_on": ["step_01"],
    }
    norm, errors = planner.validate_plan_data(plan([mem(), fetch_after_report]))
    assert norm is None and any("cannot be used by research.fetch" in e for e in errors)

    # Risk/attempts are normalized from registry policy for external writes.
    issue = {
        "id": "step_03",
        "description": "Open issue",
        "tool": "github.create_issue",
        "arguments": {"owner": "acme", "repo": "robot", "title": "Issue title", "body": "Body"},
        "expected_output": "issue",
        "depends_on": [],
        "risk": "read",
        "max_attempts": 5,
    }
    norm, errors = planner.validate_plan_data(plan([mem(), mem("step_02"), issue]))
    assert errors == [] and norm is not None
    external = norm["steps"][2]
    assert external["risk"] == "external_write" and external["max_attempts"] == 1
    db.close()


def _async_plan(settings, registry, task, snapshot, project=None):
    planner = Planner(settings=settings, registry=registry, connector_discovery=None, model_client=None)
    return asyncio.run(
        planner.create_plan(
            task=task,
            memory_context={"memories": [], "context_text": "No relevant memories found.", "count": 0},
            project=project,
            connector_snapshot=snapshot,
        )
    )


def test_heuristic_plan_demo_research_schedule_and_truthful_connector_status(tmp_path):
    settings, db, repo, user, registry = _setup(tmp_path)
    task = {"id": "tsk_demo", "user_id": user["id"], "objective": "Research five robotics companies, compare their products and publicly available pricing, create a sourced research report, save the report to my connected workspace, and schedule a reminder for tomorrow."}
    snapshot = {"mode": "unavailable", "connections": [], "restricted": [], "available": [], "error": "No gateway"}
    plan, intent = _async_plan(settings, registry, task, snapshot)
    tools = [s["tool"] for s in plan["steps"]]
    assert tools == [
        "memory.search",
        "research.search",
        "research.fetch",
        "artifact.generate_report",
        "connector.status",
        "schedule.create",
    ]
    assert [s["id"] for s in plan["steps"]] == [f"step_{i:02d}" for i in range(1, 7)]
    assert plan["steps"][1]["arguments"]["query"] == "robotics companies product portfolio"
    assert plan["steps"][3]["arguments"]["title"] == "Robotics Company Comparison"
    assert "use_step" in plan["steps"][2]["arguments"]
    sched_args = plan["steps"][5]["arguments"]
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
    assert sched_args["schedule_expression"].startswith(tomorrow + "T09:00:00Z")
    assert "connected workspace" in sched_args["objective"]
    assert intent["deliverable"]["type"] == "markdown_report"
    assert "external_write" not in intent["risk_indicators"]
    db.close()


def test_heuristic_planner_github_and_box_connected_vs_unavailable(tmp_path):
    settings, db, repo, user, registry = _setup(tmp_path)
    unavailable = {"mode": "unavailable", "connections": [], "restricted": [], "available": [], "error": "none"}
    connected = {
        "mode": "sprites_gateway",
        "connections": [
            {"name": "github", "provider": "github", "status": "connected", "gateway_base_url": "http://sprite.internal/v1/gateway/github/c1", "supported_tools": ["github.create_issue"]},
            {"name": "box", "provider": "box", "status": "connected", "gateway_base_url": "http://sprite.internal/v1/gateway/box/c2", "supported_tools": ["box.upload_report"]},
        ],
        "restricted": [],
        "available": [],
        "error": None,
    }

    issue_obj = "Open a GitHub issue in acme/robot titled 'Flaky connector test' about intermittent failures"
    with pytest.raises(OrbitError) as exc:
        _async_plan(settings, registry, {"id": "t1", "user_id": user["id"], "objective": issue_obj}, unavailable)
    assert exc.value.code == ErrorCode.CONNECTOR_UNAVAILABLE
    assert "sprite-env connectors find github" in exc.value.message

    plan, _ = _async_plan(settings, registry, {"id": "t2", "user_id": user["id"], "objective": issue_obj}, connected)
    tools = [s["tool"] for s in plan["steps"]]
    assert tools == ["memory.search", "github.create_issue"]
    assert plan["steps"][1]["risk"] == "external_write" and plan["steps"][1]["max_attempts"] == 1
    assert plan["steps"][1]["arguments"]["owner"] == "acme" and plan["steps"][1]["arguments"]["repo"] == "robot"

    box_obj = "Create a report on our project status and upload it to Box"
    plan, _ = _async_plan(settings, registry, {"id": "t3", "user_id": user["id"], "objective": box_obj}, connected)
    tools = [s["tool"] for s in plan["steps"]]
    assert tools[-1] == "box.upload_report" and "artifact.generate_report" in tools
    assert plan["steps"][-1]["arguments"]["use_step"] == "step_02" or plan["steps"][-1]["arguments"]["use_step"] == "step_03"
    with pytest.raises(OrbitError) as exc:
        _async_plan(settings, registry, {"id": "t4", "user_id": user["id"], "objective": box_obj}, unavailable)
    assert exc.value.code == ErrorCode.CONNECTOR_UNAVAILABLE
    db.close()


def test_heuristic_planner_reminder_and_memory_only(tmp_path):
    settings, db, repo, user, registry = _setup(tmp_path)
    snapshot = {"mode": "unavailable", "connections": [], "restricted": [], "available": [], "error": "No gateway"}
    plan, intent = _async_plan(
        settings,
        registry,
        {"id": "t1", "user_id": user["id"], "objective": "Remind me to submit the expense report tomorrow at 8am"},
        snapshot,
    )
    assert [s["tool"] for s in plan["steps"]] == ["memory.search", "schedule.create"]
    expr = plan["steps"][1]["arguments"]["schedule_expression"]
    assert expr.endswith("T08:00:00Z")
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
    assert expr.startswith(tomorrow)
    assert "submit the expense report" in plan["steps"][1]["arguments"]["objective"]

    plan, _ = _async_plan(
        settings,
        registry,
        {"id": "t2", "user_id": user["id"], "objective": "Remember that I prefer concise weekly summaries"},
        snapshot,
    )
    assert [s["tool"] for s in plan["steps"]] == ["memory.search", "memory.save"]
    assert "concise weekly summaries" in plan["steps"][1]["arguments"]["content"]

    with pytest.raises(OrbitError) as exc:
        _async_plan(
            settings,
            registry,
            {"id": "t3", "user_id": user["id"], "objective": "Delete all files and wipe the database"},
            snapshot,
        )
    assert exc.value.code == ErrorCode.VALIDATION_ERROR
    db.close()


def test_titles_preserve_acronyms_and_requested_item_count():
    assert derive_title("Prepare a project status brief for UI QA and deliver a Markdown report") == "Project Status UI QA Report"
    assert derive_title("Prepare a project status brief for ui qa and deliver a Markdown report") == "Project Status UI QA Report"
    assert derive_title("Prepare a status brief for QA Alpha and deliver a Markdown report") == "Status QA Alpha Report"
    assert requested_item_count("Research three robotics companies and compare products") == 3
    assert requested_item_count("Compare 2 products with sources") == 2
    assert requested_item_count("Research robotics companies") is None


def test_heuristic_plan_respects_requested_research_count(tmp_path):
    settings, db, repo, user, registry = _setup(tmp_path)
    snapshot = {"mode": "unavailable", "connections": [], "restricted": [], "available": [], "error": "No gateway"}
    plan, _ = _async_plan(
        settings,
        registry,
        {
            "id": "t3",
            "user_id": user["id"],
            "objective": "Research three robotics companies, compare their products and publicly available pricing, and create a sourced research report for UI QA.",
        },
        snapshot,
    )
    search = next(s for s in plan["steps"] if s["tool"] == "research.search")
    fetch = next(s for s in plan["steps"] if s["tool"] == "research.fetch")
    assert search["arguments"]["max_results"] == 3
    assert fetch["arguments"]["max_pages"] == 3
    db.close()


def test_reminder_and_memory_commands_are_narrow_and_timezone_aware(tmp_path):
    # Reminder: "review the research report" must not trigger research/report steps.
    fixed_now = datetime(2026, 12, 29, 20, 0, tzinfo=timezone.utc)  # 12:00 PST
    sched = detect_schedule(
        "Remind me to review the research report tomorrow at 9am.",
        now=fixed_now,
        tz_name="America/Los_Angeles",
    )
    assert sched is not None
    assert sched["timezone"] == "America/Los_Angeles"
    assert sched["expression"] == "2026-12-30T17:00:00Z"
    assert "review the research report" in sched["objective"]

    settings, db, repo, user, registry = _setup(tmp_path)
    snapshot = {"mode": "unavailable", "connections": [], "restricted": [], "available": [], "error": "No gateway"}
    plan, intent = _async_plan(
        settings,
        registry,
        {
            "id": "t-reminder",
            "user_id": user["id"],
            "objective": "Remind me to review the research report tomorrow at 9am.",
            "timezone": "America/Los_Angeles",
        },
        snapshot,
    )
    assert [s["tool"] for s in plan["steps"]] == ["memory.search", "schedule.create"]
    sched_args = plan["steps"][1]["arguments"]
    assert sched_args["timezone"] == "America/Los_Angeles"
    assert sched_args["schedule_expression"].endswith("T17:00:00Z")
    assert intent["deliverable"]["type"] == "scheduled_followup"
    assert intent["signals"]["research"] is False and intent["signals"]["report"] is False

    # Memory save: incidental words like "reports" and "pricing" must not trigger a report.
    memory_objective = (
        "Remember that I prefer all reports in concise bullet points and always label unverified pricing."
    )
    plan2, intent2 = _async_plan(
        settings,
        registry,
        {"id": "t-memory", "user_id": user["id"], "objective": memory_objective},
        snapshot,
    )
    assert [s["tool"] for s in plan2["steps"]] == ["memory.search", "memory.save"]
    assert "concise bullet points" in plan2["steps"][1]["arguments"]["content"]
    assert intent2["deliverable"]["type"] == "memory_entry"
    assert intent2["deliverable"]["title"] == "Memory Note"
    assert intent2["signals"]["research"] is False and intent2["signals"]["report"] is False
    db.close()


def test_heuristic_plan_retry_limit_matches_configured_setting(tmp_path):
    settings, db, repo, user, registry = _setup(tmp_path, max_attempts=3)
    snapshot = {"mode": "unavailable", "connections": [], "restricted": [], "available": [], "error": "No gateway"}
    plan, _ = _async_plan(
        settings,
        registry,
        {"id": "t-retry", "user_id": user["id"], "objective": "Remind me to call Alex tomorrow at 9am."},
        snapshot,
    )
    memory_search = next(s for s in plan["steps"] if s["tool"] == "memory.search")
    schedule_step = next(s for s in plan["steps"] if s["tool"] == "schedule.create")
    assert memory_search["max_attempts"] == 3
    assert schedule_step["max_attempts"] == 1
    db.close()
