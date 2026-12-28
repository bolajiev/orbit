"""Tool registry: the only source of tools the planner may select."""
from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Literal

from pydantic import ValidationError

from ..errors import ErrorCode, OrbitError, ToolError
from ..utils import redact_mapping, redact_text, truncate
from . import filesystem, memory_tools, scheduler_tool
from .connector_tools import box as box_tools
from .connector_tools import github as github_tools
from .connector_tools import status as connector_status_tools
from .context import ToolContext
from .research import research_fetch_tool, research_search_tool
from .schemas import (
    BoxListFolderArgs,
    BoxUploadReportArgs,
    ConnectorReadArgs,
    ConnectorStatusArgs,
    GenerateReportArgs,
    GithubCreateIssueArgs,
    GithubRepoActivityArgs,
    MemorySaveArgs,
    MemorySearchArgs,
    ProjectGetArgs,
    ResearchFetchArgs,
    ResearchSearchArgs,
    ScheduleCreateArgs,
    ToolArgs,
)

log = logging.getLogger("orbit.tools")

Risk = Literal["read", "local_write", "external_write", "destructive"]


@dataclass
class ToolSpec:
    name: str
    description: str
    args_model: type[ToolArgs]
    handler: Callable[[ToolContext, Any], Awaitable[dict[str, Any]]]
    risk: Risk
    category: str
    timeout_seconds: int = 60
    requires_connector: str | None = None
    requires_approval: bool = False
    enabled: bool = True

    def args_schema(self) -> dict[str, Any]:
        return self.args_model.model_json_schema()

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "risk": self.risk,
            "category": self.category,
            "requires_connector": self.requires_connector,
            "requires_approval": self.requires_approval,
            "timeout_seconds": self.timeout_seconds,
            "args_schema": self.args_schema(),
        }


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._tools:
            raise ValueError(f"Duplicate tool: {spec.name}")
        self._tools[spec.name] = spec

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def require(self, name: str) -> ToolSpec:
        spec = self._tools.get(name)
        if spec is None:
            raise OrbitError(ErrorCode.TOOL_NOT_FOUND, f"Tool '{name}' is not registered.")
        return spec

    def all(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def names(self) -> list[str]:
        return list(self._tools.keys())

    def catalog(self) -> list[dict[str, Any]]:
        return [spec.as_dict() for spec in self._tools.values() if spec.enabled]

    def validate_args(self, name: str, raw_args: dict[str, Any]) -> ToolArgs:
        spec = self.require(name)
        if not isinstance(raw_args, dict):
            raise ToolError(ErrorCode.TOOL_ARGUMENT_INVALID, "Tool arguments must be a JSON object.")
        try:
            return spec.args_model.model_validate(raw_args)
        except ValidationError as exc:
            first = exc.errors()[0] if exc.errors() else {}
            loc = ".".join(str(p) for p in first.get("loc", []))
            msg = first.get("msg", "invalid arguments")
            raise ToolError(
                ErrorCode.TOOL_ARGUMENT_INVALID,
                f"Invalid arguments for {name}" + (f" ({loc})" if loc else "") + f": {truncate(msg, 180)}",
                retryable=False,
            ) from exc

    def input_summary(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        """Safe, compact argument summary for events (never credentials)."""
        spec = self.require(name)
        out: dict[str, Any] = {}
        for k, v in args.items():
            if k in ("body", "content", "query", "objective", "title", "focus"):
                out[k] = truncate(str(v), 180)
            elif isinstance(v, list):
                out[k] = [truncate(str(x), 120) for x in v[:8]]
            elif isinstance(v, (str, int, float, bool)) or v is None:
                out[k] = truncate(str(v), 160) if isinstance(v, str) else v
            else:
                out[k] = "[object]"
        return redact_mapping(out)

    def resolve_action(
        self, name: str, args: dict[str, Any], prior_results: dict[str, dict[str, Any]]
    ) -> dict[str, Any]:
        """Resolve reference arguments and compute an approval-binding hash."""
        spec = self.require(name)
        resolved: dict[str, Any] = dict(args)
        summary = f"Run {name}"
        target: str | None = None
        if name == "github.create_issue":
            summary = f'Open a GitHub issue in {args.get("owner")}/{args.get("repo")}: "{truncate(str(args.get("title", "")), 140)}"'
            target = f"github:{args.get('owner')}/{args.get('repo')}"
        elif name == "box.upload_report":
            artifact_id = args.get("artifact_id")
            if args.get("use_step"):
                if args["use_step"] not in prior_results:
                    raise ToolError(
                        ErrorCode.TOOL_ARGUMENT_INVALID,
                        f"Referenced step '{args['use_step']}' has not completed.",
                    )
                prior = prior_results[args["use_step"]]
                artifact_id = prior.get("artifact_id") or artifact_id
                resolved["artifact_id"] = artifact_id
                resolved["filename"] = prior.get("filename")
            if not artifact_id:
                raise ToolError(
                    ErrorCode.TOOL_ARGUMENT_INVALID,
                    "Box upload requires a completed report artifact.",
                )
            filename = resolved.get("filename") or artifact_id
            summary = f'Upload report "{truncate(str(filename), 100)}" to Box folder {args.get("folder_id", "0")}'
            target = f"box:folder:{args.get('folder_id', '0')}"
        elif spec.risk == "external_write":
            summary = f"Run external action {name}"
            target = spec.requires_connector or name
        action_hash = hashlib.sha256(f"{name}:{_canonical(resolved)}".encode("utf-8")).hexdigest()
        return {
            "resolved": resolved,
            "summary": summary,
            "target": target,
            "action_hash": action_hash,
        }

    def safe_result_summary(self, name: str, result: dict[str, Any] | None) -> dict[str, Any]:
        res = result if isinstance(result, dict) else {}
        if name == "research.search":
            return {
                "provider": res.get("provider"),
                "query": truncate(str(res.get("query", "")), 120),
                "source_count": len(res.get("sources") or []),
                "sources": [
                    {
                        "title": truncate(str(s.get("title", "")), 90),
                        "url": s.get("url"),
                        "domain": s.get("domain"),
                        "retrieved_at": s.get("retrieved_at"),
                    }
                    for s in (res.get("sources") or [])[:6]
                    if isinstance(s, dict)
                ],
            }
        if name == "research.fetch":
            return {
                "succeeded": res.get("succeeded", 0),
                "failed": res.get("failed", 0),
                "documents": [
                    {
                        "title": truncate(str(d.get("title", "")), 90),
                        "url": d.get("url"),
                        "status": d.get("status"),
                        "claims": len(d.get("claims") or []),
                        "pricing_mentions": len(d.get("pricing_mentions") or []),
                        "retrieved_at": d.get("retrieved_at"),
                    }
                    for d in (res.get("documents") or [])[:6]
                    if isinstance(d, dict)
                ],
            }
        if name == "artifact.generate_report":
            return {
                "artifact_id": res.get("artifact_id"),
                "filename": res.get("filename"),
                "title": res.get("title"),
                "size_bytes": res.get("size_bytes"),
                "sources_count": res.get("sources_count"),
                "fetched_sources_count": res.get("fetched_sources_count"),
                "pricing_mentions_found": res.get("pricing_mentions_found"),
            }
        if name == "memory.search":
            return {
                "query": truncate(str(res.get("query", "")), 120),
                "count": res.get("count", len(res.get("memories") or [])),
                "memory_ids": [m.get("id") for m in (res.get("memories") or [])[:8] if isinstance(m, dict)],
            }
        if name == "memory.save":
            return {
                "memory_id": res.get("memory_id"),
                "memory_type": res.get("memory_type"),
                "project_id": res.get("project_id"),
            }
        if name == "project.get":
            proj = res.get("project") or {}
            return {
                "project_id": proj.get("id"),
                "project_name": proj.get("name"),
                "recent_tasks": len(res.get("recent_tasks") or []),
            }
        if name == "schedule.create":
            return {
                "schedule_id": res.get("schedule_id"),
                "name": res.get("name"),
                "next_run_at": res.get("next_run_at"),
                "timezone": res.get("timezone"),
                "kind": res.get("kind"),
                "schedule_expression": res.get("schedule_expression"),
                "automation_status": res.get("automation_status"),
            }
        if name == "connector.status":
            return {
                "mode": res.get("mode"),
                "checked_at": res.get("checked_at"),
                "connected": [c.get("name") for c in (res.get("connected") or [])],
                "restricted": [c.get("name") for c in (res.get("restricted") or [])],
                "available": [c.get("name") for c in (res.get("available") or [])],
                "error": truncate(str(res.get("error") or ""), 160) or None,
            }
        if name == "connector.read":
            return {
                "connector": res.get("connector"),
                "provider": res.get("provider"),
                "source": res.get("source"),
                "operation": res.get("operation"),
                "request": res.get("request"),
                "upstream_status": res.get("upstream_status"),
                "item_count": res.get("item_count"),
                "items": (res.get("items") or [])[:5],
                "fields": (res.get("fields") or [])[:20],
                "retrieved_at": res.get("retrieved_at"),
            }
        if name in (
            "github.get_repo_activity",
            "github.create_issue",
            "box.list_folder",
            "box.upload_report",
        ):
            out = {
                k: res.get(k)
                for k in (
                    "connector",
                    "source",
                    "operation",
                    "repository",
                    "folder_id",
                    "upstream_status",
                    "retrieved_at",
                    "request",
                    "issue_number",
                    "issue_url",
                    "box_file_id",
                    "box_file_name",
                    "filename",
                    "issues_status",
                    "issues_error",
                )
                if res.get(k) is not None
            }
            if "issues" in res:
                out["issue_count"] = len(res.get("issues") or [])
            if "entries" in res:
                out["entry_count"] = len(res.get("entries") or [])
            if isinstance(out.get("request"), dict):
                out["request"] = {
                    "method": out["request"].get("method"),
                    "path": truncate(str(out["request"].get("path")), 160),
                }
            return out
        # Generic safe default
        fallback = redact_mapping(res)
        try:
            text = json.dumps(fallback, ensure_ascii=False, default=str)
        except (TypeError, ValueError):
            text = "{}"
        return {"summary": truncate(text, 600)}


def build_registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(
        ToolSpec(
            name="memory.search",
            description="Retrieve relevant durable memories (long-term preferences/project context and episodic task outcomes) for a query.",
            args_model=MemorySearchArgs,
            handler=memory_tools.memory_search,
            risk="read",
            category="memory",
            timeout_seconds=20,
        )
    )
    reg.register(
        ToolSpec(
            name="memory.save",
            description="Save an explicit user-approved durable fact or preference to long-term memory. Never store secrets.",
            args_model=MemorySaveArgs,
            handler=memory_tools.memory_save,
            risk="local_write",
            category="memory",
            timeout_seconds=20,
        )
    )
    reg.register(
        ToolSpec(
            name="project.get",
            description="Read the selected project's description and recent task outcomes for context.",
            args_model=ProjectGetArgs,
            handler=memory_tools.project_get,
            risk="read",
            category="projects",
            timeout_seconds=20,
        )
    )
    reg.register(
        ToolSpec(
            name="research.search",
            description="Search the web (Wikipedia public API) for sources relevant to a query. Returns attributable source titles, URLs, domains, snippets and retrieval timestamps.",
            args_model=ResearchSearchArgs,
            handler=research_search_tool,
            risk="read",
            category="research",
            timeout_seconds=45,
        )
    )
    reg.register(
        ToolSpec(
            name="research.fetch",
            description="Fetch and extract factual claims and pricing mentions from search sources (reference the search step id) or explicit URLs. Bounded by max_pages.",
            args_model=ResearchFetchArgs,
            handler=research_fetch_tool,
            risk="read",
            category="research",
            timeout_seconds=90,
        )
    )
    reg.register(
        ToolSpec(
            name="artifact.generate_report",
            description="Generate a sourced Markdown report deliverable from prior research/memory step results. Saves it to Orbit's durable artifact storage.",
            args_model=GenerateReportArgs,
            handler=filesystem.generate_report,
            risk="local_write",
            category="artifacts",
            timeout_seconds=60,
        )
    )
    reg.register(
        ToolSpec(
            name="schedule.create",
            description="Create a durable scheduled task (5-field cron or one-time ISO-8601 timestamp) and register a Sprite Automation when configured.",
            args_model=ScheduleCreateArgs,
            handler=scheduler_tool.schedule_create,
            risk="local_write",
            category="scheduling",
            timeout_seconds=30,
        )
    )
    reg.register(
        ToolSpec(
            name="connector.status",
            description="Discover available Sprites Connectors and report their truthful status (connected/restricted/available/none).",
            args_model=ConnectorStatusArgs,
            handler=connector_status_tools.connector_status,
            risk="read",
            category="connectors",
            timeout_seconds=20,
        )
    )
    reg.register(
        ToolSpec(
            name="connector.read",
            description="Perform a read-only GET against a connected custom API Sprites Connector's configured read-only endpoint and return a safe summary.",
            args_model=ConnectorReadArgs,
            handler=connector_status_tools.connector_read,
            risk="read",
            category="connectors",
            timeout_seconds=45,
        )
    )
    reg.register(
        ToolSpec(
            name="github.get_repo_activity",
            description="Through a connected GitHub Sprites Connector, read repository metadata and recent open issues/PRs.",
            args_model=GithubRepoActivityArgs,
            handler=github_tools.github_get_repo_activity,
            risk="read",
            category="connectors",
            requires_connector="github",
            timeout_seconds=45,
        )
    )
    reg.register(
        ToolSpec(
            name="github.create_issue",
            description="Through a connected GitHub Sprites Connector, open an issue in a repository. External write: requires explicit user approval bound to exact arguments.",
            args_model=GithubCreateIssueArgs,
            handler=github_tools.github_create_issue,
            risk="external_write",
            category="connectors",
            requires_connector="github",
            requires_approval=True,
            timeout_seconds=45,
        )
    )
    reg.register(
        ToolSpec(
            name="box.list_folder",
            description="Through a connected Box Sprites Connector, list items in a folder.",
            args_model=BoxListFolderArgs,
            handler=box_tools.box_list_folder,
            risk="read",
            category="connectors",
            requires_connector="box",
            timeout_seconds=45,
        )
    )
    reg.register(
        ToolSpec(
            name="box.upload_report",
            description="Through a connected Box Sprites Connector, upload a generated Orbit report to a folder. External write: requires explicit user approval bound to the exact artifact and folder.",
            args_model=BoxUploadReportArgs,
            handler=box_tools.box_upload_report,
            risk="external_write",
            category="connectors",
            requires_connector="box",
            requires_approval=True,
            timeout_seconds=90,
        )
    )
    return reg
