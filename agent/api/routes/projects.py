"""Project routes."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from ...errors import ErrorCode, OrbitError
from ..dependencies import get_current_user, get_rt

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _normalize_project_name(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Project name cannot be blank.")
    if len(cleaned) > 120:
        raise ValueError("Project name must be at most 120 characters.")
    return cleaned


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return _normalize_project_name(v)


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str | None) -> str:
        if v is None:
            raise ValueError("Project name cannot be blank.")
        return _normalize_project_name(v)


@router.get("")
async def list_projects(
    request: Request, current: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    rt = get_rt(request)
    projects = rt.repo.list_projects(current["id"])
    return {"projects": projects, "count": len(projects)}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    request: Request,
    current: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    rt = get_rt(request)
    project = rt.repo.create_project(
        current["id"], payload.name, (payload.description or "").strip() or None
    )
    return {"project": project}


@router.get("/{project_id}")
async def get_project(
    project_id: str, request: Request, current: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    rt = get_rt(request)
    project = rt.repo.get_project(current["id"], project_id)
    if not project:
        raise OrbitError(ErrorCode.NOT_FOUND, "Project not found.")
    tasks, _ = rt.repo.list_tasks(current["id"], project_id=project_id, limit=10)
    return {"project": project, "recent_tasks": tasks}


@router.patch("/{project_id}")
async def update_project(
    project_id: str,
    payload: ProjectUpdate,
    request: Request,
    current: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    rt = get_rt(request)
    existing = rt.repo.get_project(current["id"], project_id)
    if not existing:
        raise OrbitError(ErrorCode.NOT_FOUND, "Project not found.")
    updates = payload.model_dump(exclude_unset=True)
    if "description" in updates and isinstance(updates["description"], str):
        updates["description"] = updates["description"].strip() or None
    updated = rt.repo.update_project(current["id"], project_id, updates)
    return {"project": updated}


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: str, request: Request, current: dict[str, Any] = Depends(get_current_user)
):
    rt = get_rt(request)
    if not rt.repo.delete_project(current["id"], project_id):
        raise OrbitError(ErrorCode.NOT_FOUND, "Project not found.")
    return None
