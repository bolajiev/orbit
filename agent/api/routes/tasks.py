"""Task routes: create, list, detail, approvals, cancel, SSE events, activity."""
from __future__ import annotations

import asyncio
import json
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, Query, Request, status
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from ...errors import ErrorCode, OrbitError
from ...utils import truncate
from ..dependencies import get_current_user, get_rt, require_owned_task

router = APIRouter(prefix="/api", tags=["tasks"])

TERMINAL_STATUSES = {"completed", "failed", "cancelled"}
TERMINAL_EVENTS = {"task.completed", "task.failed", "task.cancelled"}


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    objective: str = Field(min_length=3, max_length=2000)
    project_id: str | None = Field(default=None, max_length=64)
    execution_mode: Literal["autonomous"] = "autonomous"
    timezone: str | None = Field(default=None, max_length=64)

    @field_validator("timezone")
    @classmethod
    def _timezone(cls, v: str | None) -> str:
        name = (v or "UTC").strip() or "UTC"
        try:
            ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("unknown time zone") from exc
        return name


class ApprovalDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approval_id: str | None = Field(default=None, max_length=64)
    note: str | None = Field(default=None, max_length=500)
    reason: str | None = Field(default=None, max_length=500)


def task_detail(rt: Any, user_id: str, task_id: str) -> dict[str, Any]:
    task = rt.repo.get_task_for_user(user_id, task_id)
    if not task:
        raise OrbitError(ErrorCode.NOT_FOUND, "Task not found.")
    steps = rt.repo.list_steps(task_id)
    approvals = rt.repo.list_approvals(task_id)
    artifacts = rt.repo.list_artifacts(user_id, task_id=task_id)
    usage = rt.repo.task_usage(task_id)
    latest_seq = rt.repo.latest_event_seq(task_id)
    out = dict(task)
    out.update(
        {
            "steps": steps,
            "approvals": approvals,
            "artifacts": artifacts,
            "usage": usage,
            "latest_event_seq": latest_seq,
        }
    )
    return out


@router.post("/tasks", status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreate,
    request: Request,
    current: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    rt = get_rt(request)
    objective = " ".join(payload.objective.split())
    if len(objective) < 3:
        raise OrbitError(ErrorCode.VALIDATION_ERROR, "Objective is too short.")
    if payload.project_id:
        if not rt.repo.get_project(current["id"], payload.project_id):
            raise OrbitError(ErrorCode.NOT_FOUND, "Project not found.")
    task = rt.repo.create_task(
        current["id"],
        objective,
        payload.project_id,
        payload.execution_mode,
        timezone=payload.timezone or "UTC",
    )
    rt.worker.wake()
    return {
        "id": task["id"],
        "status": task["status"],
        "objective": task["objective"],
        "project_id": task.get("project_id"),
        "execution_mode": task["execution_mode"],
        "timezone": task.get("timezone"),
        "created_at": task["created_at"],
    }


@router.get("/tasks")
async def list_tasks(
    request: Request,
    current: dict[str, Any] = Depends(get_current_user),
    status_filter: str | None = Query(default=None, alias="status"),
    project_id: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=200),
    sort: str = Query(default="created_desc"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    rt = get_rt(request)
    valid_status = {
        "queued",
        "planning",
        "awaiting_approval",
        "running",
        "retrying",
        "completed",
        "failed",
        "cancelled",
    }
    if status_filter and status_filter not in valid_status:
        raise OrbitError(ErrorCode.VALIDATION_ERROR, "Unknown task status filter.")
    if sort not in ("created_desc", "created_asc", "updated_desc", "oldest"):
        raise OrbitError(ErrorCode.VALIDATION_ERROR, "Unknown sort order.")
    if project_id:
        if not rt.repo.get_project(current["id"], project_id):
            raise OrbitError(ErrorCode.NOT_FOUND, "Project not found.")
    tasks, total = rt.repo.list_tasks(
        current["id"],
        status=status_filter,
        project_id=project_id,
        q=q,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return {"tasks": tasks, "total": total, "limit": limit, "offset": offset}


@router.get("/tasks/{task_id}")
async def get_task(
    task_id: str, request: Request, current: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    rt = get_rt(request)
    return task_detail(rt, current["id"], task_id)


@router.post("/tasks/{task_id}/approve")
async def approve_task(
    task_id: str,
    request: Request,
    payload: ApprovalDecision | None = None,
    current: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    rt = get_rt(request)
    require_owned_task(rt, current["id"], task_id)
    await rt.orchestrator.approve_task(
        current["id"],
        task_id,
        approval_id=payload.approval_id if payload else None,
        note=payload.note if payload else None,
    )
    return task_detail(rt, current["id"], task_id)


@router.post("/tasks/{task_id}/reject")
async def reject_task(
    task_id: str,
    request: Request,
    payload: ApprovalDecision | None = None,
    current: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    rt = get_rt(request)
    require_owned_task(rt, current["id"], task_id)
    await rt.orchestrator.reject_task(
        current["id"],
        task_id,
        approval_id=payload.approval_id if payload else None,
        reason=(payload.reason or payload.note) if payload else None,
    )
    return task_detail(rt, current["id"], task_id)


@router.post("/tasks/{task_id}/cancel")
async def cancel_task(
    task_id: str, request: Request, current: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    rt = get_rt(request)
    rt.orchestrator.cancel_task(current["id"], task_id)
    return task_detail(rt, current["id"], task_id)


@router.get("/tasks/{task_id}/events/history")
async def task_events_history(
    task_id: str,
    request: Request,
    current: dict[str, Any] = Depends(get_current_user),
    after: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=1000),
) -> dict[str, Any]:
    rt = get_rt(request)
    task = require_owned_task(rt, current["id"], task_id)
    events = rt.repo.list_events(task_id, after=after, limit=limit)
    return {
        "task_id": task_id,
        "task_status": task["status"],
        "events": events,
        "latest_seq": rt.repo.latest_event_seq(task_id),
        "has_more": len(events) == limit,
    }


def _sse_format(ev: dict[str, Any]) -> str:
    data = {
        "event_id": ev["id"],
        "task_id": ev["task_id"],
        "event_type": ev["event_type"],
        "timestamp": ev["created_at"],
        "payload": ev["payload"],
        "seq": ev["seq"],
    }
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"id: {ev['seq']}\nevent: {ev['event_type']}\ndata: {encoded}\n\n"


@router.get("/tasks/{task_id}/events")
async def task_events_stream(
    task_id: str,
    request: Request,
    current: dict[str, Any] = Depends(get_current_user),
    after: int | None = Query(default=None, ge=0),
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
):
    rt = get_rt(request)
    require_owned_task(rt, current["id"], task_id)
    cursor = after if after is not None else 0
    if after is None and last_event_id and last_event_id.strip().isdigit():
        cursor = int(last_event_id.strip())

    async def event_generator():
        nonlocal cursor
        yield "retry: 2000\n\n"
        idle_ticks = 0
        started = asyncio.get_event_loop().time()
        while True:
            try:
                if await request.is_disconnected():
                    break
            except Exception:
                pass
            events = rt.repo.list_events(task_id, after=cursor, limit=200)
            if events:
                for ev in events:
                    cursor = ev["seq"]
                    yield _sse_format(ev)
                idle_ticks = 0
            else:
                idle_ticks += 1
                if idle_ticks % 40 == 0:
                    yield ": keep-alive\n\n"
            task = rt.repo.get_task(task_id)
            if task is None:
                break
            latest = rt.repo.latest_event_seq(task_id)
            if task["status"] in TERMINAL_STATUSES and latest <= cursor:
                yield "event: stream.end\ndata: {}\n\n"
                break
            if asyncio.get_event_loop().time() - started > 900:
                yield "event: stream.end\ndata: {}\n\n"
                break
            await asyncio.sleep(0.25)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/activity")
async def recent_activity(
    request: Request,
    current: dict[str, Any] = Depends(get_current_user),
    limit: int = Query(default=15, ge=1, le=100),
) -> dict[str, Any]:
    rt = get_rt(request)
    events = rt.repo.list_recent_activity(current["id"], limit=limit)
    return {
        "events": [
            {
                "seq": e["seq"],
                "event_id": e["id"],
                "task_id": e["task_id"],
                "event_type": e["event_type"],
                "timestamp": e["created_at"],
                "task_objective": truncate(e["task_objective"], 160),
                "payload": e["payload"],
            }
            for e in events
        ]
    }
