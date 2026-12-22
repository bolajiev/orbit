"""Shared tool execution context."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..artifacts.generator import ArtifactGenerator
from ..database.repository import Repository
from ..errors import ErrorCode, ToolError
from ..integrations.connector_client import ConnectorClient
from ..integrations.connector_discovery import ConnectorDiscovery
from ..memory.manager import MemoryManager
from ..scheduler.service import SchedulerService
from .research import ResearchService


@dataclass
class ToolContext:
    settings: Any
    repo: Repository
    user_id: str
    task_id: str
    step_id: str
    step_key: str
    project_id: str | None
    objective: str
    memory: MemoryManager
    research: ResearchService
    artifact_generator: ArtifactGenerator
    connector_discovery: ConnectorDiscovery
    connector_client: ConnectorClient
    scheduler: SchedulerService
    prior_results: dict[str, dict[str, Any]] = field(default_factory=dict)

    def prior(self, key: str | None) -> dict[str, Any]:
        if not key:
            raise ToolError(
                ErrorCode.TOOL_ARGUMENT_INVALID,
                "A referenced step id is required for this tool call.",
            )
        result = self.prior_results.get(key)
        if not isinstance(result, dict):
            raise ToolError(
                ErrorCode.TOOL_ARGUMENT_INVALID,
                f"Referenced step '{key}' has not completed or produced no result.",
            )
        return result
