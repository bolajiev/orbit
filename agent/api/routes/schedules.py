"""Schedule routes: create, list, update/pause, delete."""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ...errors import ErrorCode, OrbitError
from ..dependencies import get_current_user, get_rt

router = APIRouter(prefix="/api/schedules", tags=["schedules"])


class ScheduleTemplate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    objective: str = Field(min_length=3, max_length=2000)
    project_id: str | None = Field(default=None, max_length=64)
    execution_mode: Literal["autonomous"] = "autonomous"


class ScheduleCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schedule_expression: str = Field(min_length=1, max_length=120)
    timezone: str = Field(default="UTC", min_length=1, max_length=64)
    name: str | None = Field(default=None, max_length=80)
    objective: str | None = Field(default=None, min_length=3, max_length=2000)
    project_id: str | None = Field(default=None, max_length=64)
    task_template: ScheduleTemplate | None = None

    @model_validator(mode="after")
    def _template(self) -> "ScheduleCreateRequest":
        if not self.task_template and not self.objective:
            raise ValueError("provide objective or task_template")
        return self

    def build_template(self) -> dict[str, Any]:
        if self.task_template:
            return self.task_template.model_dump()
        return {
            "objective": self.objective,
            "project_id": self.project_id,
            "execution_mode": "autonomous",
        }


class ScheduleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, max_length=80)
    enabled: bool | None = None
    schedule_expression: str | None = Field(default=None, min_length=1, max_length=120)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    objective: str | None = Field(default=None, min_length=3, max_length=2000)
    task_template: ScheduleTemplate | None = None


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_schedule(
    payload: ScheduleCreateRequest,
    request: Request,
    current: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    rt = get_rt(request)
    schedule = await rt.scheduler.create_schedule(
        user_id=current["id"],
        template=payload.build_template(),
        expression=payload.schedule_expression,
        timezone_name=payload.timezone,
        name=payload.name,
    )
    return {"schedule": schedule}


@router.get("")
async def list_schedules(
    request: Request, current: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    rt = get_rt(request)
    schedules = rt.repo.list_schedules(current["id"])
    return {"schedules": schedules, "count": len(schedules)}


@router.get("/{schedule_id}")
async def get_schedule(
    schedule_id: str, request: Request, current: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    rt = get_rt(request)
    schedule = rt.repo.get_schedule(current["id"], schedule_id)
    if not schedule:
        raise OrbitError(ErrorCode.NOT_FOUND, "Schedule not found.")
    schedule["runs"] = rt.repo.list_schedule_runs(schedule_id, limit=20)
    return {"schedule": schedule}


@router.patch("/{schedule_id}")
async def update_schedule(
    schedule_id: str,
    payload: ScheduleUpdateRequest,
    request: Request,
    current: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    rt = get_rt(request)
    raw = payload.model_dump(exclude_unset=True)
    updates: dict[str, Any] = {}
    if "name" in raw:
        updates["name"] = raw["name"]
    if "enabled" in raw and raw["enabled"] is not None:
        updates["enabled"] = bool(raw["enabled"])
    if "schedule_expression" in raw and raw["schedule_expression"] is not None:
        updates["schedule_expression"] = raw["schedule_expression"]
    if "timezone" in raw and raw["timezone"] is not None:
        updates["timezone"] = raw["timezone"]
    if raw.get("task_template"):
        updates["task_template"] = raw["task_template"]
    elif raw.get("objective"):
        updates["task_template"] = {"objective": raw["objective"]}
    if not updates:
        raise OrbitError(ErrorCode.VALIDATION_ERROR, "No schedule changes were provided.")
    schedule = await rt.scheduler.update_schedule(current["id"], schedule_id, updates)
    return {"schedule": schedule}


@router.post("/{schedule_id}/run", status_code=status.HTTP_201_CREATED)
async def run_schedule_now(
    schedule_id: str,
    request: Request,
    current: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    rt = get_rt(request)
    return await rt.scheduler.run_now(current["id"], schedule_id)


@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_schedule(
    schedule_id: str, request: Request, current: dict[str, Any] = Depends(get_current_user)
):
    rt = get_rt(request)
    if not await rt.scheduler.delete_schedule(current["id"], schedule_id):
        raise OrbitError(ErrorCode.NOT_FOUND, "Schedule not found.")
    return None
