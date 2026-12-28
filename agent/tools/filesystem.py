"""Local artifact/file tool handlers. All writes are confined to the artifact dir."""
from __future__ import annotations

from typing import Any

from ..errors import ErrorCode, ToolError
from ..utils import truncate
from .context import ToolContext
from .schemas import GenerateReportArgs


async def generate_report(ctx: ToolContext, args: GenerateReportArgs) -> dict[str, Any]:
    search_sources: list[dict[str, Any]] = []
    documents: list[dict[str, Any]] = []
    memories: list[dict[str, Any]] = []
    seen_mem: set[str] = set()
    for key in args.use_steps:
        try:
            result = ctx.prior(key)
        except ToolError:
            raise
        if "documents" in result and isinstance(result["documents"], list):
            documents.extend(d for d in result["documents"] if isinstance(d, dict))
        if "sources" in result and isinstance(result["sources"], list):
            search_sources.extend(s for s in result["sources"] if isinstance(s, dict))
        if "memories" in result and isinstance(result["memories"], list):
            for m in result["memories"]:
                if isinstance(m, dict) and m.get("id") not in seen_mem:
                    seen_mem.add(m.get("id"))
                    memories.append(m)
    from ..core.intent import requested_item_count

    requested_count = requested_item_count(ctx.objective)
    if requested_count:
        documents = documents[:requested_count]
        search_sources = search_sources[:requested_count]
    task = ctx.repo.get_task(ctx.task_id)
    for m in ((task or {}).get("memory_context") or {}).get("memories", []):
        if isinstance(m, dict) and m.get("id") and m["id"] not in seen_mem:
            seen_mem.add(m["id"])
            memories.append(m)
    if args.memory_query:
        for m in ctx.memory.list(ctx.user_id, q=args.memory_query, limit=20):
            if m["memory_type"] not in ("long_term", "episodic"):
                continue
            if m.get("source_task_id") == ctx.task_id:
                continue
            if m["id"] in seen_mem:
                continue
            seen_mem.add(m["id"])
            memories.append(m)
            if len(memories) >= 8:
                break
    if not search_sources and not documents and not memories:
        # A report can still be produced, but make the limitation explicit.
        pass
    project = None
    if args.include_project_context and ctx.project_id:
        project = ctx.repo.get_project(ctx.user_id, ctx.project_id)
    fetch_result = {"documents": documents} if documents else None
    search_result = {"sources": search_sources} if search_sources else None
    result = ctx.artifact_generator.generate_report(
        user_id=ctx.user_id,
        task_id=ctx.task_id,
        project_id=ctx.project_id,
        objective=ctx.objective,
        title=args.title,
        objective_summary=ctx.objective,
        search_result=search_result,
        fetch_result=fetch_result,
        memories=memories[:8],
        project=project,
    )
    return result


async def artifact_metadata(ctx: ToolContext, artifact_id: str) -> dict[str, Any]:
    artifact = ctx.repo.get_artifact(ctx.user_id, artifact_id)
    if not artifact:
        raise ToolError(ErrorCode.NOT_FOUND, "Artifact not found.")
    return {
        "artifact_id": artifact["id"],
        "filename": artifact["filename"],
        "title": artifact.get("title"),
        "mime_type": artifact["mime_type"],
        "size_bytes": artifact["size_bytes"],
        "created_at": artifact["created_at"],
    }
