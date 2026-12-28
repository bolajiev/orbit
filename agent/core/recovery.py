"""Startup recovery for interrupted tasks.

Rules:
* Planning with no persisted plan/steps is safely requeued.
* Interrupted read/local steps are retried (bounded by max_attempts).
* Interrupted external writes are ambiguous: they move to awaiting_approval
  with a recovery approval so the user explicitly decides whether to retry.
* Completed steps are never repeated.
"""
from __future__ import annotations

import hashlib
import logging
from typing import Any

from ..errors import ErrorCode, OrbitError
from ..utils import utcnow_iso
from .state_machine import TERMINAL_STEP, TERMINAL_TASK, TaskStatus

log = logging.getLogger("orbit.recovery")


def recover_on_startup(rt: Any) -> list[dict[str, Any]]:
    repo = rt.repo
    actions: list[dict[str, Any]] = []
    tasks = repo.list_tasks_by_status(
        [
            TaskStatus.PLANNING.value,
            TaskStatus.RUNNING.value,
            TaskStatus.RETRYING.value,
            TaskStatus.AWAITING_APPROVAL.value,
        ]
    )
    for task in tasks:
        task_id = task["id"]
        status = task["status"]
        if status == TaskStatus.PLANNING.value:
            steps = repo.list_steps(task_id)
            if not steps:
                repo.update_task(
                    task_id,
                    {
                        "status": TaskStatus.QUEUED.value,
                        "plan_json": None,
                        "started_at": None,
                        "completed_at": None,
                        "error_code": None,
                        "error_message": None,
                    },
                )
                repo.add_event(
                    task_id,
                    "task.recovery.detected",
                    {
                        "task_id": task_id,
                        "previous_status": "planning",
                        "action": "requeued_planning",
                        "detail": "Interrupted before a plan was persisted; safely requeued.",
                    },
                )
                actions.append({"task_id": task_id, "action": "requeued_planning"})
            else:
                repo.update_task(task_id, {"status": TaskStatus.RUNNING.value})
                repo.add_event(
                    task_id,
                    "task.recovery.detected",
                    {
                        "task_id": task_id,
                        "previous_status": "planning",
                        "action": "resumed_running",
                        "detail": "Plan was persisted before interruption; resuming execution.",
                    },
                )
                actions.append({"task_id": task_id, "action": "resumed_running"})
            continue

        steps = repo.list_steps(task_id)
        if not steps:
            if status == TaskStatus.AWAITING_APPROVAL.value:
                # Nothing to approve: fail cleanly rather than hanging.
                rt.orchestrator.fail_task(
                    task_id,
                    ErrorCode.DATABASE_ERROR,
                    "Recovered an awaiting-approval task with no executable steps.",
                    record_episode=False,
                )
                actions.append({"task_id": task_id, "action": "failed_no_steps"})
            else:
                repo.update_task(task_id, {"status": TaskStatus.FAILED.value, "completed_at": utcnow_iso(), "error_code": "DATABASE_ERROR", "error_message": "Task has no steps."})
                repo.add_event(task_id, "task.failed", {"task_id": task_id, "code": "DATABASE_ERROR", "message": "Task has no steps."})
                actions.append({"task_id": task_id, "action": "failed_no_steps"})
            continue

        if all(s["status"] in TERMINAL_STEP for s in steps):
            if all(s["status"] == "completed" for s in steps):
                rt.orchestrator.complete_task(task_id, steps)
                actions.append({"task_id": task_id, "action": "finalized_completed"})
            elif any(s["status"] == "failed" for s in steps):
                failed = next(s for s in steps if s["status"] == "failed")
                rt.orchestrator.fail_task(
                    task_id,
                    failed.get("error_code") or ErrorCode.TOOL_FAILED.value,
                    failed.get("error_message") or "A step failed before restart.",
                    step_id=failed["id"],
                )
                actions.append({"task_id": task_id, "action": "finalized_failed"})
            else:
                repo.update_task(task_id, {"status": TaskStatus.CANCELLED.value, "completed_at": utcnow_iso()})
                repo.add_event(task_id, "task.cancelled", {"task_id": task_id, "reason": "Recovered cancelled task state"})
                actions.append({"task_id": task_id, "action": "finalized_cancelled"})
            continue

        prior = {
            s["key"]: s["result"]
            for s in steps
            if s["status"] == "completed" and isinstance(s.get("result"), dict)
        }
        resumed_safe: list[str] = []
        awaiting_external: list[str] = []
        failed_task = False
        task_force_awaiting = False
        for step in steps:
            if step["status"] not in ("running", "awaiting_approval"):
                continue
            spec = rt.registry.get(step["tool_name"])
            is_external = bool(spec and (spec.risk == "external_write" or spec.requires_approval))
            if step["status"] == "running":
                if is_external and step.get("in_flight"):
                    # Ambiguous external side effect: require explicit review.
                    pending = repo.get_pending_approval(task_id, step["id"])
                    if not pending:
                        summary = f'Recovery review: external action "{step["description"]}" was in flight when Orbit stopped.'
                        target = None
                        action_hash = hashlib.sha256(
                            f"recovery:{task_id}:{step['id']}:{step.get('attempt_count', 0)}".encode()
                        ).hexdigest()
                        try:
                            resolution = rt.registry.resolve_action(
                                step["tool_name"], step.get("arguments") or {}, prior
                            )
                            summary = f'Recovery review: {resolution["summary"]} (was in flight when Orbit stopped)'
                            target = resolution["target"]
                            action_hash = resolution["action_hash"]
                        except Exception:
                            pass
                        pending = repo.create_approval(
                            task_id,
                            step["id"],
                            summary,
                            action_hash,
                            target,
                        )
                        repo.update_step(
                            step["id"],
                            {
                                "status": "awaiting_approval",
                                "in_flight": 0,
                                "error_code": None,
                                "error_message": None,
                                "max_attempts": max(int(step["max_attempts"]), int(step["attempt_count"]) + 1),
                            },
                        )
                        repo.add_event(
                            task_id,
                            "task.approval.required",
                            {
                                "task_id": task_id,
                                "approval_id": pending["id"],
                                "step_id": step["id"],
                                "step_key": step["key"],
                                "tool": step["tool_name"],
                                "action_summary": pending["action_summary"],
                                "target": pending.get("target"),
                                "reason": "An external write was in flight when Orbit stopped. Approving retries the exact action; reject to stop.",
                            },
                        )
                    else:
                        repo.update_step(
                            step["id"],
                            {
                                "status": "awaiting_approval",
                                "in_flight": 0,
                                "max_attempts": max(int(step["max_attempts"]), int(step["attempt_count"]) + 1),
                            },
                        )
                    awaiting_external.append(step["key"])
                    task_force_awaiting = True
                    repo.add_event(
                        task_id,
                        "task.recovery.detected",
                        {
                            "task_id": task_id,
                            "previous_status": status,
                            "action": "blocked_external_write_for_review",
                            "step_id": step["id"],
                            "step_key": step["key"],
                            "detail": "Ambiguous in-flight external write requires user review; it will not be retried blindly.",
                        },
                    )
                    actions.append(
                        {"task_id": task_id, "action": "blocked_external_write", "step_key": step["key"]}
                    )
                else:
                    if int(step["attempt_count"]) >= int(step["max_attempts"]):
                        repo.update_step(
                            step["id"],
                            {
                                "status": "failed",
                                "in_flight": 0,
                                "error_code": ErrorCode.TOOL_FAILED.value,
                                "error_message": "Interrupted after exhausting retry attempts.",
                                "completed_at": utcnow_iso(),
                            },
                        )
                        repo.add_event(
                            task_id,
                            "task.recovery.detected",
                            {
                                "task_id": task_id,
                                "previous_status": status,
                                "action": "failed_exhausted_step",
                                "step_id": step["id"],
                                "step_key": step["key"],
                            },
                        )
                        rt.orchestrator.fail_task(
                            task_id,
                            ErrorCode.TOOL_FAILED,
                            "A running step was interrupted after exhausting its retry attempts.",
                            step_id=step["id"],
                        )
                        actions.append({"task_id": task_id, "action": "failed_exhausted_step", "step_key": step["key"]})
                        failed_task = True
                        break
                    # Safe read/local step: reset to retrying, keeping attempt count.
                    repo.update_step(
                        step["id"],
                        {
                            "status": "retrying",
                            "in_flight": 0,
                            "error_code": None,
                            "error_message": "Recovered after interruption; safe to retry.",
                        },
                    )
                    resumed_safe.append(step["key"])
                    repo.add_event(
                        task_id,
                        "task.recovery.detected",
                        {
                            "task_id": task_id,
                            "previous_status": status,
                            "action": "retry_safe_step",
                            "step_id": step["id"],
                            "step_key": step["key"],
                            "tool": step["tool_name"],
                            "risk": spec.risk if spec else "unknown",
                            "detail": "Interrupted read/local step is safe to retry.",
                        },
                    )
                    actions.append(
                        {"task_id": task_id, "action": "retry_safe_step", "step_key": step["key"]}
                    )
            elif step["status"] == "awaiting_approval":
                latest = repo.latest_approval_for_step(step["id"])
                if latest and latest["status"] == "approved":
                    # Keep task runnable so the executor can proceed.
                    pass
                elif latest and latest["status"] == "pending":
                    task_force_awaiting = True
                elif latest and latest["status"] in ("rejected", "cancelled", "superseded"):
                    repo.update_step(
                        step["id"],
                        {
                            "status": "failed",
                            "error_code": ErrorCode.APPROVAL_REJECTED.value,
                            "error_message": "Approval was rejected or superseded before restart.",
                            "completed_at": utcnow_iso(),
                        },
                    )
                    rt.orchestrator.fail_task(
                        task_id,
                        ErrorCode.APPROVAL_REJECTED,
                        "The required approval is no longer valid.",
                        step_id=step["id"],
                    )
                    failed_task = True
                    break
                else:
                    # Orphaned awaiting step: create a recovery approval.
                    summary = f'Recovery review: approve "{step["description"]}"'
                    action_hash = hashlib.sha256(f"recovery:{task_id}:{step['id']}".encode()).hexdigest()
                    try:
                        resolution = rt.registry.resolve_action(
                            step["tool_name"], step.get("arguments") or {}, prior
                        )
                        summary = resolution["summary"]
                        action_hash = resolution["action_hash"]
                    except Exception:
                        pass
                    approval = repo.create_approval(
                        task_id, step["id"], summary, action_hash, None
                    )
                    task_force_awaiting = True
                    repo.add_event(
                        task_id,
                        "task.approval.required",
                        {
                            "task_id": task_id,
                            "approval_id": approval["id"],
                            "step_id": step["id"],
                            "step_key": step["key"],
                            "tool": step["tool_name"],
                            "action_summary": approval["action_summary"],
                            "reason": "Recovered an approval request that was not persisted.",
                        },
                    )
                    actions.append({"task_id": task_id, "action": "recreated_approval", "step_key": step["key"]})

        if failed_task:
            continue
        current = repo.get_task(task_id) or task
        if current["status"] in TERMINAL_TASK:
            continue
        if task_force_awaiting and current["status"] != TaskStatus.AWAITING_APPROVAL.value:
            repo.update_task(
                task_id,
                {"status": TaskStatus.AWAITING_APPROVAL.value, "error_code": None, "error_message": None},
            )
            actions.append({"task_id": task_id, "action": "awaiting_approval_review"})
        else:
            # Running or retrying: worker will resume from the next non-terminal step.
            new_status = TaskStatus.RUNNING.value
            if current["status"] != new_status:
                repo.update_task(task_id, {"status": new_status})
            if resumed_safe or status in ("running", "retrying"):
                repo.add_event(
                    task_id,
                    "task.recovery.resumed",
                    {
                        "task_id": task_id,
                        "previous_status": status,
                        "action": "resume",
                        "retried_steps": resumed_safe,
                        "pending_steps": [
                            s["key"] for s in steps if s["status"] not in TERMINAL_STEP
                        ],
                    },
                )
                actions.append({"task_id": task_id, "action": "resume", "step_keys": resumed_safe})
    return actions
