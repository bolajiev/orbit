"""Memory routes: list, search, read, create (user-approved), delete."""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from ...errors import ErrorCode, OrbitError
from ..dependencies import get_current_user, get_rt

router = APIRouter(prefix="/api/memory", tags=["memory"])


class MemoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=3, max_length=4000)
    project_id: str | None = Field(default=None, max_length=64)


@router.get("")
async def list_memory(
    request: Request,
    current: dict[str, Any] = Depends(get_current_user),
    q: str | None = Query(default=None, max_length=200),
    memory_type: Literal["long_term", "episodic", "working"] | None = Query(default=None),
    project_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
) -> dict[str, Any]:
    rt = get_rt(request)
    if project_id and not rt.repo.get_project(current["id"], project_id):
        raise OrbitError(ErrorCode.NOT_FOUND, "Project not found.")
    memories = rt.memory.list(
        current["id"], q=q, memory_type=memory_type, project_id=project_id, limit=limit
    )
    return {"memories": memories, "count": len(memories)}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_memory(
    payload: MemoryCreate,
    request: Request,
    current: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    rt = get_rt(request)
    if payload.project_id and not rt.repo.get_project(current["id"], payload.project_id):
        raise OrbitError(ErrorCode.NOT_FOUND, "Project not found.")
    memory = rt.memory.create_user_memory(
        current["id"], payload.content.strip(), project_id=payload.project_id
    )
    return {"memory": memory}


@router.get("/{memory_id}")
async def get_memory(
    memory_id: str, request: Request, current: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    rt = get_rt(request)
    memory = rt.memory.get(current["id"], memory_id)
    if not memory:
        raise OrbitError(ErrorCode.NOT_FOUND, "Memory not found.")
    return {"memory": memory}


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_memory(
    memory_id: str, request: Request, current: dict[str, Any] = Depends(get_current_user)
):
    rt = get_rt(request)
    if not rt.memory.delete(current["id"], memory_id):
        raise OrbitError(ErrorCode.NOT_FOUND, "Memory not found.")
    return None
