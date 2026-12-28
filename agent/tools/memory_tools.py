"""Memory and project tool handlers."""
from __future__ import annotations

from typing import Any

from ..errors import ErrorCode, ToolError
from ..utils import truncate
from .context import ToolContext
from .schemas import MemorySaveArgs, MemorySearchArgs, ProjectGetArgs


async def memory_search(ctx: ToolContext, args: MemorySearchArgs) -> dict[str, Any]:
    allowed_types = set(args.memory_types) if args.memory_types else {"long_term", "episodic"}
    rows = ctx.memory.list(ctx.user_id, q=args.query, limit=40)
    results = []
    for m in rows:
        if m["memory_type"] not in allowed_types:
            continue
        if m.get("source_task_id") == ctx.task_id:
            continue
        results.append(
            {
                "id": m["id"],
                "memory_type": m["memory_type"],
                "content": truncate(m["content"], 700),
                "project_id": m.get("project_id"),
                "project_name": m.get("project_name"),
                "source_task_id": m.get("source_task_id"),
                "created_at": m["created_at"],
            }
        )
        if len(results) >= args.limit:
            break
    return {"query": args.query, "memories": results, "count": len(results)}


async def memory_save(ctx: ToolContext, args: MemorySaveArgs) -> dict[str, Any]:
    project_id = args.project_id if args.project_id is not None else ctx.project_id
    if project_id and not ctx.repo.get_project(ctx.user_id, project_id):
        raise ToolError(ErrorCode.NOT_FOUND, "Project for memory was not found.")
    mem = ctx.memory.save_approved_fact(
        ctx.user_id,
        args.content,
        project_id=project_id,
        source_task_id=ctx.task_id,
    )
    return {
        "memory_id": mem["id"],
        "memory_type": mem["memory_type"],
        "content": mem["content"],
        "project_id": mem.get("project_id"),
        "created_at": mem["created_at"],
    }


async def project_get(ctx: ToolContext, args: ProjectGetArgs) -> dict[str, Any]:
    pid = args.project_id or ctx.project_id
    if not pid:
        return {"project": None, "recent_tasks": []}
    project = ctx.repo.get_project(ctx.user_id, pid)
    if not project:
        raise ToolError(ErrorCode.NOT_FOUND, "Project not found.")
    tasks, _ = ctx.repo.list_tasks(ctx.user_id, project_id=pid, limit=5)
    return {
        "project": {
            "id": project["id"],
            "name": project["name"],
            "description": project.get("description"),
            "created_at": project["created_at"],
            "task_count": project.get("task_count", 0),
        },
        "recent_tasks": [
            {
                "id": t["id"],
                "objective": truncate(t["objective"], 200),
                "status": t["status"],
                "created_at": t["created_at"],
                "result_summary": truncate(t.get("result_summary") or "", 300) or None,
            }
            for t in tasks
        ],
    }
