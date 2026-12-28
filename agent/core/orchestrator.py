"""Task orchestration helpers: approvals, cancellation, completion and summaries."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable

from ..database.repository import Repository
from ..errors import ErrorCode, OrbitError
from ..utils import parse_iso, truncate, utcnow_iso
from .policy import PolicyEngine
from .state_machine import (
    TERMINAL_STEP,
    TERMINAL_TASK,
    TaskStatus,
    transition_step,
    transition_task,
)

log = logging.getLogger("orbit.orchestrator")


def completed_results(repo: Repository, task_id: str) -> dict[str, dict[str, Any]]:
    return {
        s["key"]: s["result"]
        for s in repo.list_steps(task_id)
        if s["status"] == "completed" and isinstance(s.get("result"), dict)
    }


def build_task_summary(steps: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for step in steps:
        if step.get("status") != "completed":
            continue
        tool = step.get("tool_name")
        res = step.get("result") or {}
        if not isinstance(res, dict):
            continue
        if tool == "research.search":
            n = len(res.get("sources") or [])
            parts.append(f"found {n} research source{'s' if n != 1 else ''}")
        elif tool == "research.fetch":
            parts.append(
                f"extracted facts from {res.get('succeeded', 0)} of {len(res.get('documents') or [])} retrieved source pages"
            )
        elif tool == "artifact.generate_report":
            parts.append(
                f'created deliverable "{res.get("title") or res.get("filename")}" '
                f"({res.get("sources_count", 0)} sources, {res.get('size_bytes', 0)} bytes)"
            )
        elif tool == "connector.read":
            count = res.get("item_count") if res.get("item_count") is not None else len(res.get("items") or [])
            parts.append(
                f'read {count} item{"s" if count != 1 else ""} from {res.get("connector")} '
                f'via the Sprites connector gateway (HTTP {res.get("upstream_status")})'
            )
        elif tool == "connector.status":
            connected = res.get("connected") or []
            if connected:
                names = ", ".join(str(c.get("name")) for c in connected[:4])
                parts.append(f"verified connected connectors: {names}")
            else:
                mode = res.get("mode") or "unavailable"
                parts.append(
                    f"no connected workspace connector was available (connector gateway: {mode}); deliverable saved to Orbit's durable storage"
                )
        elif tool == "github.get_repo_activity":
            parts.append(
                f'read GitHub repository {res.get("repository")} via the Sprites connector gateway '
                f'(HTTP {res.get("upstream_status")}, {len(res.get("issues") or [])} recent items)'
            )
        elif tool == "github.create_issue":
            parts.append(
                f'opened GitHub issue #{res.get("issue_number")} in {res.get("repository")} '
                f'({res.get("issue_url")})'
            )
        elif tool == "box.upload_report":
            parts.append(
                f'uploaded report "{res.get("filename")}" to Box folder {res.get("folder_id")} '
                f'(file id {res.get("box_file_id")})'
            )
        elif tool == "box.list_folder":
            parts.append(f'listed {len(res.get("entries") or [])} items in Box folder {res.get("folder_id")}')
        elif tool == "schedule.create":
            parts.append(
                f'scheduled "{res.get("name") or "follow-up"}" for {res.get("next_run_at")} '
                f'(automation: {res.get("automation_status")})'
            )
        elif tool == "memory.save":
            parts.append("saved a durable memory")
        elif tool == "memory.search":
            count = res.get("count", len(res.get("memories") or []))
            if count:
                parts.append(f"used {count} relevant memory record{'s' if count != 1 else ''}")
        elif tool == "project.get":
            project = res.get("project") or {}
            if project.get("name"):
                parts.append(f'loaded project context "{project.get("name")}"')
    if not parts:
        return "Task completed."
    summary = "; ".join(parts)
    return (summary[0].upper() + summary[1:] + ".")[:2000]


class Orchestrator:
    def __init__(
        self,
        *,
        settings: Any,
        repo: Repository,
        memory: Any,
        registry: Any,
        connector_discovery: Any,
        connector_client: Any,
        policy: PolicyEngine,
    ) -> None:
        self.settings = settings
        self.repo = repo
        self.memory = memory
        self.registry = registry
        self.connector_discovery = connector_discovery
        self.connector_client = connector_client
        self.policy = policy
        self.wake: Callable[[], None] | None = None

    def set_wake_callback(self, fn: Callable[[], None] | None) -> None:
        self.wake = fn

    def notify(self) -> None:
        if self.wake:
            try:
                self.wake()
            except Exception:
                pass

    def record_episode_safe(
        self,
        task: dict[str, Any],
        *,
        status: str,
        summary: str,
        artifact_ids: list[str] | None = None,
    ) -> None:
        try:
            steps = self.repo.list_steps(task["id"])
            self.memory.record_episode(
                user_id=task["user_id"],
                task_id=task["id"],
                project_id=task.get("project_id"),
                objective=task["objective"],
                status=status,
                summary=summary,
                tool_names=[s["tool_name"] for s in steps],
                artifact_ids=artifact_ids or [],
            )
        except Exception as exc:  # pragma: no cover - episodic memory must not break task flow
            log.warning("Failed to record episodic memory: %s", type(exc).__name__)

    def fail_task(
        self,
        task_id: str,
        code: ErrorCode | str,
        message: str,
        *,
        step_id: str | None = None,
        record_episode: bool = True,
    ) -> dict[str, Any] | None:
        task = self.repo.get_task(task_id)
        if task is None:
            return None
        if task["status"] in TERMINAL_TASK or task["cancel_requested"]:
            return task
        safe_message = truncate(str(message), 500)
        code_value = code.value if isinstance(code, ErrorCode) else str(code)
        try:
            updated = transition_task(
                self.repo,
                task_id,
                TaskStatus.FAILED.value,
                extra_fields={"error_code": code_value, "error_message": safe_message},
            )
        except OrbitError:
            updated = self.repo.update_task(
                task_id,
                {
                    "status": TaskStatus.FAILED.value,
                    "error_code": code_value,
                    "error_message": safe_message,
                    "completed_at": utcnow_iso(),
                },
            )
            if updated is None:
                return None
        self.repo.add_event(
            task_id,
            "task.failed",
            {
                "task_id": task_id,
                "code": code_value,
                "message": safe_message,
                "step_id": step_id,
                "status": "failed",
            },
        )
        if record_episode:
            self.record_episode_safe(updated, status="failed", summary=f"Failed ({code_value}): {safe_message}")
        return updated

    def complete_task(self, task_id: str, steps: list[dict[str, Any]]) -> dict[str, Any] | None:
        task = self.repo.get_task(task_id)
        if task is None or task["status"] in TERMINAL_TASK or task["cancel_requested"]:
            return task
        summary = build_task_summary(steps)
        if task["status"] == TaskStatus.RETRYING.value:
            task = transition_task(self.repo, task_id, TaskStatus.RUNNING.value)
        elif task["status"] == TaskStatus.PLANNING.value:
            task = transition_task(self.repo, task_id, TaskStatus.RUNNING.value)
        if task["status"] != TaskStatus.RUNNING.value:
            return task
        artifacts = self.repo.list_artifacts(task["user_id"], task_id=task_id)
        updated = transition_task(
            self.repo,
            task_id,
            TaskStatus.COMPLETED.value,
            extra_fields={"result_summary": summary, "error_code": None, "error_message": None},
        )
        duration_seconds: float | None = None
        if task.get("started_at"):
            try:
                duration_seconds = round(
                    (datetime.now(timezone.utc) - parse_iso(task["started_at"])).total_seconds(), 1
                )
            except Exception:
                duration_seconds = None
        self.repo.add_event(
            task_id,
            "task.completed",
            {
                "task_id": task_id,
                "status": "completed",
                "summary": summary,
                "duration_seconds": duration_seconds,
                "artifacts": [
                    {
                        "id": a["id"],
                        "filename": a["filename"],
                        "title": a.get("title"),
                        "mime_type": a["mime_type"],
                        "size_bytes": a["size_bytes"],
                    }
                    for a in artifacts
                ],
            },
        )
        self.record_episode_safe(
            updated,
            status="completed",
            summary=summary,
            artifact_ids=[a["id"] for a in artifacts],
        )
        return updated

    async def approve_task(
        self, user_id: str, task_id: str, *, approval_id: str | None = None, note: str | None = None
    ) -> dict[str, Any]:
        task = self.repo.get_task_for_user(user_id, task_id)
        if task is None:
            raise OrbitError(ErrorCode.NOT_FOUND, "Task not found.")
        if task["status"] != TaskStatus.AWAITING_APPROVAL.value:
            raise OrbitError(
                ErrorCode.INVALID_TRANSITION,
                "Task is not awaiting approval.",
                task_id=task_id,
            )
        approval = self.repo.get_pending_approval(task_id)
        if approval is None:
            raise OrbitError(ErrorCode.NOT_FOUND, "No pending approval for this task.", task_id=task_id)
        if approval_id and approval_id != approval["id"]:
            raise OrbitError(ErrorCode.CONFLICT, "That approval is no longer pending.", task_id=task_id)
        step = self.repo.get_step(approval["step_id"]) if approval.get("step_id") else None
        if step is None:
            raise OrbitError(ErrorCode.DATABASE_ERROR, "Approval step is missing.", task_id=task_id)
        prior = completed_results(self.repo, task_id)
        try:
            decision = self.policy.evaluate_step(
                tool_name=step["tool_name"],
                raw_args=step.get("arguments") or {},
                prior_results=prior,
                task=task,
                step=step,
                approval=None,
            )
        except OrbitError:
            raise
        spec = decision.tool
        if spec.requires_connector:
            await self.connector_discovery.require_connected(spec.requires_connector)
        if decision.action_hash != approval["action_hash"]:
            # The proposed action changed since approval was requested: bind fresh approval.
            self.repo.resolve_approval(approval["id"], "superseded")
            new_approval = self.repo.create_approval(
                task_id,
                step["id"],
                decision.action_summary,
                decision.action_hash,
                decision.action_target,
            )
            self.repo.add_event(
                task_id,
                "task.approval.required",
                {
                    "task_id": task_id,
                    "approval_id": new_approval["id"],
                    "step_id": step["id"],
                    "step_key": step["key"],
                    "tool": step["tool_name"],
                    "action_summary": decision.action_summary,
                    "target": decision.action_target,
                    "reason": "The proposed action changed; a fresh approval is required.",
                },
            )
            raise OrbitError(
                ErrorCode.APPROVAL_REQUIRED,
                "The proposed action changed and requires fresh approval.",
                status_code=409,
                task_id=task_id,
                details={"approval_id": new_approval["id"]},
            )
        resolved = self.repo.resolve_approval(approval["id"], "approved")
        updated = transition_task(self.repo, task_id, TaskStatus.RUNNING.value)
        self.repo.add_event(
            task_id,
            "task.approval.resolved",
            {
                "task_id": task_id,
                "approval_id": approval["id"],
                "step_id": step["id"],
                "decision": "approved",
                "note": truncate(note or "", 240) or None,
            },
        )
        self.notify()
        return updated or task

    async def reject_task(
        self,
        user_id: str,
        task_id: str,
        *,
        approval_id: str | None = None,
        reason: str | None = None,
    ) -> dict[str, Any]:
        task = self.repo.get_task_for_user(user_id, task_id)
        if task is None:
            raise OrbitError(ErrorCode.NOT_FOUND, "Task not found.")
        if task["status"] != TaskStatus.AWAITING_APPROVAL.value:
            raise OrbitError(ErrorCode.INVALID_TRANSITION, "Task is not awaiting approval.", task_id=task_id)
        approval = self.repo.get_pending_approval(task_id)
        if approval is None:
            raise OrbitError(ErrorCode.NOT_FOUND, "No pending approval for this task.", task_id=task_id)
        if approval_id and approval_id != approval["id"]:
            raise OrbitError(ErrorCode.CONFLICT, "That approval is no longer pending.", task_id=task_id)
        self.repo.resolve_approval(approval["id"], "rejected")
        if approval.get("step_id"):
            step = self.repo.get_step(approval["step_id"])
            if step and step["status"] == "awaiting_approval":
                transition_step(
                    self.repo,
                    step["id"],
                    "failed",
                    error_code=ErrorCode.APPROVAL_REJECTED.value,
                    error_message="The external action was rejected by the user.",
                )
        self.repo.add_event(
            task_id,
            "task.approval.resolved",
            {
                "task_id": task_id,
                "approval_id": approval["id"],
                "step_id": approval.get("step_id"),
                "decision": "rejected",
                "note": truncate(reason or "", 240) or None,
            },
        )
        updated = self.fail_task(
            task_id,
            ErrorCode.APPROVAL_REJECTED,
            "The external action was rejected by the user."
            + (f" Reason: {truncate(reason, 200)}" if reason else ""),
            step_id=approval.get("step_id"),
        )
        return updated or task

    def cancel_task(self, user_id: str, task_id: str) -> dict[str, Any]:
        task, outcome = self.repo.cancel_task(user_id, task_id)
        if task is None or outcome == "not_found":
            raise OrbitError(ErrorCode.NOT_FOUND, "Task not found.")
        if outcome == "terminal":
            raise OrbitError(
                ErrorCode.CONFLICT,
                "Task has already finished and cannot be cancelled.",
                task_id=task_id,
            )
        if outcome == "cancelled":
            self.record_episode_safe(task, status="cancelled", summary="Task was cancelled by the user.")
        return task
