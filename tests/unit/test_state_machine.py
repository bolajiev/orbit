from __future__ import annotations

import pytest

from agent.core.state_machine import (
    TaskStatus,
    StepStatus,
    transition_step,
    transition_task,
    validate_step_transition,
    validate_task_transition,
)
from agent.database.db import Database
from agent.database.repository import Repository
from agent.errors import ErrorCode, OrbitError


def make_repo(tmp_path):
    db = Database(tmp_path / "orbit.db")
    repo = Repository(db)
    user = repo.create_user("sm@example.com", "hash", "SM")
    task = repo.create_task(user["id"], "Test objective for state machine")
    return db, repo, user, task


def test_task_transition_rules_and_enforcement(tmp_path):
    db, repo, user, task = make_repo(tmp_path)
    assert validate_task_transition("queued", "planning") is True
    assert validate_task_transition("queued", "completed") is False
    assert validate_task_transition("completed", "running") is False

    t = transition_task(repo, task["id"], TaskStatus.PLANNING.value)
    assert t["status"] == "planning" and t["started_at"]
    t = transition_task(repo, task["id"], TaskStatus.RUNNING.value)
    assert t["status"] == "running"
    t = transition_task(repo, task["id"], TaskStatus.AWAITING_APPROVAL.value)
    assert t["status"] == "awaiting_approval"
    t = transition_task(repo, task["id"], TaskStatus.RUNNING.value)
    t = transition_task(repo, task["id"], TaskStatus.COMPLETED.value)
    assert t["status"] == "completed" and t["completed_at"]

    with pytest.raises(OrbitError) as exc:
        transition_task(repo, task["id"], TaskStatus.RUNNING.value)
    assert exc.value.code == ErrorCode.INVALID_TRANSITION
    db.close()


def test_invalid_task_transition_from_queued_to_completed(tmp_path):
    db, repo, user, task = make_repo(tmp_path)
    with pytest.raises(OrbitError) as exc:
        transition_task(repo, task["id"], "completed")
    assert exc.value.code == ErrorCode.INVALID_TRANSITION
    assert repo.get_task(task["id"])["status"] == "queued"
    db.close()


def test_step_transition_rules(tmp_path):
    db, repo, user, task = make_repo(tmp_path)
    repo.claim_task(task["id"], ["queued"], "planning")
    repo.save_plan(
        task["id"],
        interpreted={"objective": "x"},
        memory_context={"memories": []},
        plan={"objective": "x", "deliverable": {"type": "t", "title": "t"}, "steps": []},
        steps=[
            {
                "id": "step_01",
                "description": "Search memory",
                "tool": "memory.search",
                "arguments": {"query": "hello"},
                "expected_output": "x",
                "depends_on": [],
                "risk": "read",
                "timeout_seconds": 20,
                "max_attempts": 2,
            }
        ],
    )
    steps = repo.list_steps(task["id"])
    sid = steps[0]["id"]
    assert validate_step_transition("pending", "completed") is False
    with pytest.raises(OrbitError) as exc:
        transition_step(repo, sid, "completed")
    assert exc.value.code == ErrorCode.INVALID_TRANSITION
    transition_step(repo, sid, "awaiting_approval")
    transition_step(repo, sid, "failed", error_code="X", error_message="blocked")
    with pytest.raises(OrbitError):
        transition_step(repo, sid, "running")
    db.close()


def test_claim_step_is_atomic_and_respects_cancellation(tmp_path):
    db, repo, user, task = make_repo(tmp_path)
    repo.claim_task(task["id"], ["queued"], "planning")
    repo.save_plan(
        task["id"],
        interpreted={},
        memory_context={},
        plan={},
        steps=[
            {
                "id": "step_01",
                "description": "d",
                "tool": "memory.search",
                "arguments": {"query": "q"},
                "expected_output": "e",
                "depends_on": [],
                "risk": "read",
                "timeout_seconds": 20,
                "max_attempts": 1,
            }
        ],
    )
    transition_task(repo, task["id"], "running")
    sid = repo.list_steps(task["id"])[0]["id"]
    cancelled = repo.cancel_task(user["id"], task["id"])
    assert cancelled[1] == "cancelled"
    claimed = repo.claim_step(task["id"], sid, ["pending"])
    assert claimed is None
    db.close()
