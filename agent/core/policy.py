"""Policy engine: tool availability, schema, risk, approval binding and limits."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from ..database.repository import Repository
from ..errors import ErrorCode, OrbitError
from ..tools.registry import ToolRegistry, ToolSpec
from ..utils import parse_iso

log = logging.getLogger("orbit.policy")


@dataclass
class PolicyDecision:
    tool: ToolSpec
    args: dict[str, Any]
    resolved_args: dict[str, Any]
    action_summary: str
    action_target: str | None
    action_hash: str
    requires_approval: bool
    approval_satisfied: bool


class PolicyEngine:
    def __init__(self, registry: ToolRegistry, repo: Repository, settings: Any) -> None:
        self.registry = registry
        self.repo = repo
        self.settings = settings

    def check_task_budget(self, task: dict[str, Any]) -> None:
        started_raw = task.get("started_at") or task.get("created_at")
        if started_raw:
            try:
                started = parse_iso(started_raw)
                elapsed = (datetime.now(timezone.utc) - started).total_seconds()
                if elapsed > self.settings.task_timeout_seconds:
                    raise OrbitError(
                        ErrorCode.TASK_LIMIT_REACHED,
                        "Task execution exceeded the maximum allowed duration.",
                        task_id=task.get("id"),
                    )
            except OrbitError:
                raise
            except Exception:
                pass
        usage = self.repo.task_usage(task["id"])
        if usage["input_tokens"] + usage["output_tokens"] > self.settings.max_model_tokens_per_task:
            raise OrbitError(
                ErrorCode.TASK_LIMIT_REACHED,
                "Task model token budget exceeded.",
                task_id=task.get("id"),
            )
        if usage["estimated_cost"] > self.settings.max_cost_per_task_usd:
            raise OrbitError(
                ErrorCode.TASK_LIMIT_REACHED,
                "Task model cost budget exceeded.",
                task_id=task.get("id"),
            )

    def evaluate_step(
        self,
        *,
        tool_name: str,
        raw_args: dict[str, Any],
        prior_results: dict[str, dict[str, Any]],
        task: dict[str, Any],
        step: dict[str, Any],
        approval: dict[str, Any] | None = None,
    ) -> PolicyDecision:
        spec = self.registry.get(tool_name)
        if spec is None:
            raise OrbitError(ErrorCode.TOOL_NOT_FOUND, f"Tool '{tool_name}' is not registered.")
        if not spec.enabled:
            raise OrbitError(ErrorCode.POLICY_DENIED, f"Tool '{tool_name}' is disabled by policy.")
        validated = self.registry.validate_args(tool_name, raw_args)
        args = validated.model_dump()
        if spec.risk == "destructive":
            raise OrbitError(
                ErrorCode.POLICY_DENIED,
                "Destructive external actions are disabled by default.",
                task_id=task.get("id"),
            )
        self.check_task_budget(task)
        resolution = self.registry.resolve_action(tool_name, args, prior_results)
        requires_approval = spec.risk == "external_write" or spec.requires_approval
        approval_satisfied = False
        if requires_approval and approval is not None:
            approval_satisfied = (
                approval.get("status") == "approved"
                and approval.get("action_hash") == resolution["action_hash"]
                and approval.get("step_id") == step.get("id")
            )
        return PolicyDecision(
            tool=spec,
            args=args,
            resolved_args=resolution["resolved"],
            action_summary=resolution["summary"],
            action_target=resolution["target"],
            action_hash=resolution["action_hash"],
            requires_approval=requires_approval,
            approval_satisfied=approval_satisfied,
        )
