"""Task and step state machines with enforced transitions."""
from __future__ import annotations

import logging
from enum import Enum
from typing import Any, Optional

from ..database.repository import Repository
from ..errors import ErrorCode, OrbitError
from ..utils import utcnow_iso

log = logging.getLogger("orbit.state_machine")


class TaskStatus(str, Enum):
    QUEUED = "queued"
    PLANNING = "planning"
    AWAITING_APPROVAL = "awaiting_approval"
    RUNNING = "running"
    RETRYING = "retrying"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    RETRYING = "retrying"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


TERMINAL_TASK: set[str] = {
    TaskStatus.COMPLETED.value,
    TaskStatus.FAILED.value,
    TaskStatus.CANCELLED.value,
}
TERMINAL_STEP: set[str] = {
    StepStatus.COMPLETED.value,
    StepStatus.FAILED.value,
    StepStatus.SKIPPED.value,
    StepStatus.CANCELLED.value,
}
ACTIVE_TASK: set[str] = {
    TaskStatus.QUEUED.value,
    TaskStatus.PLANNING.value,
    TaskStatus.AWAITING_APPROVAL.value,
    TaskStatus.RUNNING.value,
    TaskStatus.RETRYING.value,
}

TASK_TRANSITIONS: dict[str, set[str]] = {
    TaskStatus.QUEUED.value: {TaskStatus.PLANNING.value, TaskStatus.CANCELLED.value},
    TaskStatus.PLANNING.value: {
        TaskStatus.RUNNING.value,
        TaskStatus.FAILED.value,
        TaskStatus.CANCELLED.value,
    },
    TaskStatus.RUNNING.value: {
        TaskStatus.AWAITING_APPROVAL.value,
        TaskStatus.RETRYING.value,
        TaskStatus.COMPLETED.value,
        TaskStatus.FAILED.value,
        TaskStatus.CANCELLED.value,
    },
    TaskStatus.AWAITING_APPROVAL.value: {
        TaskStatus.RUNNING.value,
        TaskStatus.FAILED.value,
        TaskStatus.CANCELLED.value,
    },
    TaskStatus.RETRYING.value: {
        TaskStatus.RUNNING.value,
        TaskStatus.FAILED.value,
        TaskStatus.CANCELLED.value,
    },
    TaskStatus.COMPLETED.value: set(),
    TaskStatus.FAILED.value: set(),
    TaskStatus.CANCELLED.value: set(),
}

STEP_TRANSITIONS: dict[str, set[str]] = {
    StepStatus.PENDING.value: {
        StepStatus.RUNNING.value,
        StepStatus.AWAITING_APPROVAL.value,
        StepStatus.SKIPPED.value,
        StepStatus.FAILED.value,
        StepStatus.CANCELLED.value,
    },
    StepStatus.RUNNING.value: {
        StepStatus.COMPLETED.value,
        StepStatus.RETRYING.value,
        StepStatus.FAILED.value,
        StepStatus.CANCELLED.value,
    },
    StepStatus.RETRYING.value: {
        StepStatus.RUNNING.value,
        StepStatus.FAILED.value,
        StepStatus.CANCELLED.value,
    },
    StepStatus.AWAITING_APPROVAL.value: {
        StepStatus.RUNNING.value,
        StepStatus.FAILED.value,
        StepStatus.CANCELLED.value,
    },
    StepStatus.COMPLETED.value: set(),
    StepStatus.FAILED.value: set(),
    StepStatus.SKIPPED.value: set(),
    StepStatus.CANCELLED.value: set(),
}


def validate_task_transition(current: str, new: str) -> bool:
    return new in TASK_TRANSITIONS.get(current, set())


def validate_step_transition(current: str, new: str) -> bool:
    return new in STEP_TRANSITIONS.get(current, set())


def transition_task(
    repo: Repository,
    task_id: str,
    new_status: str,
    *,
    extra_fields: Optional[dict[str, Any]] = None,
) -> dict:
    task = repo.get_task(task_id)
    if task is None:
        raise OrbitError(ErrorCode.NOT_FOUND, "Task not found.", task_id=task_id)
    current = task["status"]
    if not validate_task_transition(current, new_status):
        log.warning(
            "Invalid task transition task_id=%s from=%s to=%s", task_id, current, new_status
        )
        raise OrbitError(
            ErrorCode.INVALID_TRANSITION,
            f"Task cannot move from '{current}' to '{new_status}'.",
            task_id=task_id,
        )
    now = utcnow_iso()
    fields: dict[str, Any] = {"status": new_status}
    if new_status == TaskStatus.PLANNING.value and not task.get("started_at"):
        fields["started_at"] = now
    if new_status in TERMINAL_TASK:
        fields["completed_at"] = now
    if new_status != TaskStatus.FAILED.value:
        fields["error_code"] = None
        fields["error_message"] = None
    if extra_fields:
        fields.update(extra_fields)
    updated = repo.update_task(task_id, fields)
    if updated is None:
        raise OrbitError(ErrorCode.DATABASE_ERROR, "Task update failed.", task_id=task_id)
    return updated


def transition_step(repo: Repository, step_id: str, new_status: str, **extra_fields: Any) -> dict:
    step = repo.get_step(step_id)
    if step is None:
        raise OrbitError(ErrorCode.NOT_FOUND, "Task step not found.")
    current = step["status"]
    if not validate_step_transition(current, new_status):
        log.warning(
            "Invalid step transition step_id=%s from=%s to=%s", step_id, current, new_status
        )
        raise OrbitError(
            ErrorCode.INVALID_TRANSITION,
            f"Step cannot move from '{current}' to '{new_status}'.",
        )
    fields: dict[str, Any] = {"status": new_status}
    now = utcnow_iso()
    if new_status in TERMINAL_STEP:
        fields["completed_at"] = now
        fields["in_flight"] = 0
    if new_status == StepStatus.COMPLETED.value:
        fields["error_code"] = None
        fields["error_message"] = None
    fields.update(extra_fields)
    updated = repo.update_step(step_id, fields)
    if updated is None:
        raise OrbitError(ErrorCode.DATABASE_ERROR, "Step update failed.")
    return updated
