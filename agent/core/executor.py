"""Step executor: approval gating, policy, timeout, retries and durable results."""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from ..errors import ErrorCode, OrbitError, ToolError
from ..tools.context import ToolContext
from ..utils import json_dumps, redact_text, truncate, utcnow_iso
from .state_machine import (
    TERMINAL_STEP,
    TERMINAL_TASK,
    TaskStatus,
    transition_step,
    transition_task,
)

log = logging.getLogger("orbit.executor")


class ToolExecutor:
    def __init__(self, rt: Any) -> None:
        self.rt = rt

    def _add_event(self, task_id: str, event_type: str, payload: dict[str, Any]) -> None:
        self.rt.repo.add_event(task_id, event_type, payload)

    def _fail_before_start(
        self,
        task: dict[str, Any],
        step: dict[str, Any],
        code: ErrorCode,
        message: str,
    ) -> None:
        task_id = task["id"]
        step_id = step["id"]
        safe = truncate(redact_text(message, 450), 450)
        fresh = self.rt.repo.get_step(step_id)
        if fresh and fresh["status"] not in TERMINAL_STEP:
            try:
                transition_step(
                    self.rt.repo,
                    step_id,
                    "failed",
                    error_code=code.value,
                    error_message=safe,
                )
            except OrbitError:
                self.rt.repo.update_step(
                    step_id,
                    {
                        "status": "failed",
                        "error_code": code.value,
                        "error_message": safe,
                        "completed_at": utcnow_iso(),
                    },
                )
        self._add_event(
            task_id,
            "task.step.failed",
            {
                "task_id": task_id,
                "step_id": step_id,
                "key": step.get("key"),
                "description": step.get("description"),
                "tool": step.get("tool_name"),
                "status": "failed",
                "attempt_count": step.get("attempt_count", 0),
                "error_code": code.value,
                "error_message": safe,
            },
        )
        self.rt.orchestrator.fail_task(task_id, code, safe, step_id=step_id)

    async def run_step(
        self, task: dict[str, Any], step: dict[str, Any], steps: list[dict[str, Any]]
    ) -> str:
        """Run one step. Returns 'next', 'paused', 'terminal' or 'cancelled'."""
        rt = self.rt
        task_id = task["id"]
        step_id = step["id"]
        tool = step["tool_name"]
        raw_args = step.get("arguments") or {}
        spec = rt.registry.get(tool)
        if spec is None:
            self._fail_before_start(
                task, step, ErrorCode.TOOL_NOT_FOUND, f"Tool '{tool}' is not registered."
            )
            return "terminal"
        prior = {
            s["key"]: s["result"]
            for s in steps
            if s["status"] == "completed" and isinstance(s.get("result"), dict)
        }
        # Re-read task/step for fresh state
        task = rt.repo.get_task(task_id) or task
        fresh_step = rt.repo.get_step(step_id) or step

        # ---------------------------------------------------------- policy
        try:
            latest_approval = (
                rt.repo.latest_approval_for_step(step_id)
                if spec.risk == "external_write"
                else None
            )
            decision = rt.policy.evaluate_step(
                tool_name=tool,
                raw_args=raw_args,
                prior_results=prior,
                task=task,
                step=fresh_step,
                approval=latest_approval,
            )
        except OrbitError as exc:
            self._fail_before_start(task, fresh_step, exc.code, exc.message)
            return "terminal"

        # ---------------------------------------------------- approval gate
        approved_for_execution = False
        if decision.requires_approval:
            if spec.requires_connector:
                try:
                    await rt.connector_discovery.require_connected(spec.requires_connector)
                except OrbitError as exc:
                    self._fail_before_start(task, fresh_step, exc.code, exc.message)
                    return "terminal"
            latest = rt.repo.latest_approval_for_step(step_id)
            if (
                latest
                and latest["status"] == "approved"
                and latest["action_hash"] == decision.action_hash
                and latest.get("step_id") == step_id
            ):
                approved_for_execution = True
            else:
                pending = rt.repo.get_pending_approval(task_id, step_id)
                if pending and pending["action_hash"] != decision.action_hash:
                    rt.repo.resolve_approval(pending["id"], "superseded")
                    pending = None
                if pending and pending["action_hash"] == decision.action_hash:
                    # Already awaiting this exact approval.
                    task_now = rt.repo.get_task(task_id) or task
                    if task_now["status"] == TaskStatus.RUNNING.value:
                        try:
                            transition_task(rt.repo, task_id, TaskStatus.AWAITING_APPROVAL.value)
                        except OrbitError:
                            pass
                    return "paused"
                new_approval = rt.repo.create_approval(
                    task_id,
                    step_id,
                    decision.action_summary,
                    decision.action_hash,
                    decision.action_target,
                )
                if fresh_step["status"] in ("pending", "retrying"):
                    try:
                        transition_step(rt.repo, step_id, "awaiting_approval")
                    except OrbitError:
                        pass
                task_now = rt.repo.get_task(task_id) or task
                try:
                    if task_now["status"] == TaskStatus.RETRYING.value:
                        transition_task(rt.repo, task_id, TaskStatus.RUNNING.value)
                        task_now = rt.repo.get_task(task_id) or task_now
                    if task_now["status"] == TaskStatus.RUNNING.value:
                        transition_task(rt.repo, task_id, TaskStatus.AWAITING_APPROVAL.value)
                except OrbitError as exc:
                    log.warning("Approval state transition issue: %s", exc.code.value)
                self._add_event(
                    task_id,
                    "task.approval.required",
                    {
                        "task_id": task_id,
                        "approval_id": new_approval["id"],
                        "step_id": step_id,
                        "step_key": fresh_step.get("key"),
                        "tool": tool,
                        "risk": spec.risk,
                        "action_summary": decision.action_summary,
                        "target": decision.action_target,
                        "action_hash": decision.action_hash,
                        "input": rt.registry.input_summary(tool, decision.args),
                    },
                )
                return "paused"

        # ------------------------------------------------------- claim step
        allowed_statuses = ["pending", "retrying"]
        if approved_for_execution:
            allowed_statuses.append("awaiting_approval")
        claimed = rt.repo.claim_step(task_id, step_id, allowed_statuses)
        if claimed is None:
            task_now = rt.repo.get_task(task_id)
            if task_now is None:
                return "terminal"
            if task_now["cancel_requested"] or task_now["status"] == TaskStatus.CANCELLED.value:
                return "cancelled"
            if task_now["status"] in TERMINAL_TASK:
                return "terminal"
            step_now = rt.repo.get_step(step_id)
            if step_now and step_now["status"] in TERMINAL_STEP:
                if step_now["status"] == "failed":
                    if task_now["status"] not in TERMINAL_TASK:
                        rt.orchestrator.fail_task(
                            task_id,
                            step_now.get("error_code") or ErrorCode.TOOL_FAILED.value,
                            step_now.get("error_message") or "Step failed.",
                            step_id=step_id,
                        )
                    return "terminal"
                return "next"
            return "paused"

        # Task is now running for this attempt.
        task_now = rt.repo.get_task(task_id) or task
        if task_now["status"] == TaskStatus.RETRYING.value:
            try:
                transition_task(rt.repo, task_id, TaskStatus.RUNNING.value)
            except OrbitError:
                pass
        attempt = claimed["attempt_count"]
        started_at = claimed.get("started_at") or utcnow_iso()
        self._add_event(
            task_id,
            "task.step.started",
            {
                "task_id": task_id,
                "step_id": step_id,
                "key": claimed["key"],
                "sequence": claimed["sequence"],
                "description": claimed["description"],
                "tool": tool,
                "risk": spec.risk,
                "attempt": attempt,
                "max_attempts": claimed["max_attempts"],
                "started_at": started_at,
            },
        )
        input_summary = rt.registry.input_summary(tool, decision.args)
        self._add_event(
            task_id,
            "task.tool.called",
            {
                "task_id": task_id,
                "step_id": step_id,
                "key": claimed["key"],
                "tool": tool,
                "attempt": attempt,
                "input": input_summary,
            },
        )

        # ---------------------------------------------------------- execute
        ctx = ToolContext(
            settings=rt.settings,
            repo=rt.repo,
            user_id=task["user_id"],
            task_id=task_id,
            step_id=step_id,
            step_key=claimed["key"],
            project_id=task.get("project_id"),
            objective=task["objective"],
            memory=rt.memory,
            research=rt.research,
            artifact_generator=rt.artifact_generator,
            connector_discovery=rt.connector_discovery,
            connector_client=rt.connector_client,
            scheduler=rt.scheduler,
            prior_results=prior,
        )
        validated = rt.registry.validate_args(tool, raw_args)
        timeout_s = min(
            int(claimed.get("timeout_seconds") or spec.timeout_seconds),
            int(rt.settings.tool_timeout_seconds),
        )
        result: dict[str, Any] | None = None
        error: OrbitError | None = None
        started_mono = time.monotonic()
        try:
            raw_result = await asyncio.wait_for(
                spec.handler(ctx, validated), timeout=max(0.1, float(timeout_s))
            )
            if raw_result is None:
                raw_result = {}
            if not isinstance(raw_result, dict):
                raise ToolError(ErrorCode.TOOL_FAILED, "Tool returned an invalid result.", retryable=False)
            json_dumps(raw_result)  # serializability check
            result = raw_result
        except asyncio.TimeoutError:
            error = ToolError(
                ErrorCode.TOOL_TIMEOUT,
                f"Tool '{tool}' timed out after {timeout_s} seconds.",
                retryable=True,
            )
        except OrbitError as exc:
            error = exc
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # unexpected bug: log type only, never secrets/stack to user
            log.error("Unhandled tool exception tool=%s type=%s", tool, type(exc).__name__)
            error = ToolError(
                ErrorCode.TOOL_FAILED, "Tool execution failed unexpectedly.", retryable=False
            )
        duration_ms = int((time.monotonic() - started_mono) * 1000)

        # Cancellation acknowledged while the tool was running: never start another step.
        task_after = rt.repo.get_task(task_id)
        if (
            task_after is None
            or task_after["cancel_requested"]
            or task_after["status"] == TaskStatus.CANCELLED.value
        ):
            fresh = rt.repo.get_step(step_id)
            if fresh and fresh["status"] == "running":
                try:
                    transition_step(
                        rt.repo,
                        step_id,
                        "cancelled",
                        error_code=ErrorCode.TASK_CANCELLED.value,
                        error_message="Cancelled by user.",
                    )
                except OrbitError:
                    pass
            self._add_event(
                task_id,
                "task.step.cancelled",
                {
                    "task_id": task_id,
                    "step_id": step_id,
                    "key": claimed["key"],
                    "tool": tool,
                    "status": "cancelled",
                    "reason": "Task cancelled by user; no new steps will start.",
                },
            )
            return "cancelled"

        if error is None and result is not None:
            result_json = json_dumps(result)
            try:
                transition_step(
                    rt.repo,
                    step_id,
                    "completed",
                    result_json=result_json,
                    error_code=None,
                    error_message=None,
                )
            except OrbitError as exc:
                log.error("Failed to persist step completion step_id=%s code=%s", step_id, exc.code.value)
                self._fail_before_start(task, claimed, ErrorCode.DATABASE_ERROR, "Could not persist step result.")
                return "terminal"
            summary = rt.registry.safe_result_summary(tool, result)
            completed_payload: dict[str, Any] = {
                "task_id": task_id,
                "step_id": step_id,
                "key": claimed["key"],
                "tool": tool,
                "status": "completed",
                "duration_ms": duration_ms,
                "result": summary,
            }
            for key in ("connector", "upstream_status", "operation", "source"):
                if isinstance(result, dict) and result.get(key) is not None:
                    completed_payload[key] = result.get(key)
            if isinstance(result, dict) and isinstance(result.get("request"), dict):
                completed_payload["request"] = {
                    "method": result["request"].get("method"),
                    "path": truncate(str(result["request"].get("path") or ""), 160),
                }
            self._add_event(task_id, "task.tool.completed", completed_payload)
            self._add_event(
                task_id,
                "task.step.completed",
                {
                    "task_id": task_id,
                    "step_id": step_id,
                    "key": claimed["key"],
                    "sequence": claimed["sequence"],
                    "description": claimed["description"],
                    "tool": tool,
                    "status": "completed",
                    "attempt_count": attempt,
                    "duration_ms": duration_ms,
                    "result_summary": summary,
                },
            )
            return "next"

        assert error is not None
        safe_message = truncate(redact_text(error.message, 400), 400)
        fresh = rt.repo.get_step(step_id)
        attempts = int(fresh["attempt_count"]) if fresh else attempt
        max_attempts = int(fresh["max_attempts"]) if fresh else int(claimed["max_attempts"])
        retryable = bool(error.retryable) and error.code not in (
            ErrorCode.APPROVAL_REJECTED,
            ErrorCode.TASK_CANCELLED,
            ErrorCode.TOOL_ARGUMENT_INVALID,
            ErrorCode.POLICY_DENIED,
        )
        if retryable and attempts < max_attempts:
            try:
                transition_step(
                    rt.repo,
                    step_id,
                    "retrying",
                    error_code=error.code.value,
                    error_message=safe_message,
                    in_flight=0,
                )
            except OrbitError:
                rt.repo.update_step(
                    step_id,
                    {
                        "status": "retrying",
                        "error_code": error.code.value,
                        "error_message": safe_message,
                        "in_flight": 0,
                    },
                )
            task_now = rt.repo.get_task(task_id)
            if task_now and task_now["status"] == TaskStatus.RUNNING.value:
                try:
                    transition_task(rt.repo, task_id, TaskStatus.RETRYING.value)
                except OrbitError:
                    pass
            backoff = min(0.5 * (2 ** max(0, attempts - 1)), 3.0)
            self._add_event(
                task_id,
                "task.tool.failed",
                {
                    "task_id": task_id,
                    "step_id": step_id,
                    "key": claimed["key"],
                    "tool": tool,
                    "attempt": attempts,
                    "error_code": error.code.value,
                    "message": safe_message,
                    "will_retry": True,
                    "duration_ms": duration_ms,
                },
            )
            self._add_event(
                task_id,
                "task.retry.started",
                {
                    "task_id": task_id,
                    "step_id": step_id,
                    "key": claimed["key"],
                    "tool": tool,
                    "attempt": attempts,
                    "max_attempts": max_attempts,
                    "error_code": error.code.value,
                    "message": safe_message,
                    "retry_in_seconds": backoff,
                    "duration_ms": duration_ms,
                },
            )
            await asyncio.sleep(backoff)
            return "next"
        # Terminal step failure
        try:
            transition_step(
                rt.repo,
                step_id,
                "failed",
                error_code=error.code.value,
                error_message=safe_message,
                in_flight=0,
            )
        except OrbitError:
            rt.repo.update_step(
                step_id,
                {
                    "status": "failed",
                    "error_code": error.code.value,
                    "error_message": safe_message,
                    "in_flight": 0,
                    "completed_at": utcnow_iso(),
                },
            )
        self._add_event(
            task_id,
            "task.tool.failed",
            {
                "task_id": task_id,
                "step_id": step_id,
                "key": claimed["key"],
                "tool": tool,
                "attempt": attempts,
                "error_code": error.code.value,
                "message": safe_message,
                "will_retry": False,
                "duration_ms": duration_ms,
            },
        )
        self._add_event(
            task_id,
            "task.step.failed",
            {
                "task_id": task_id,
                "step_id": step_id,
                "key": claimed["key"],
                "sequence": claimed["sequence"],
                "description": claimed["description"],
                "tool": tool,
                "status": "failed",
                "attempt_count": attempts,
                "error_code": error.code.value,
                "error_message": safe_message,
            },
        )
        rt.orchestrator.fail_task(task_id, error.code, safe_message, step_id=step_id)
        return "terminal"
