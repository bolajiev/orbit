"""Internal scheduler trigger called by Sprite Automations (or scripts)."""
from __future__ import annotations

import hmac
from typing import Any

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel

from ...errors import ErrorCode, OrbitError
from ..dependencies import get_rt

router = APIRouter(prefix="/api/internal", tags=["internal"])


class TriggerBody(BaseModel):
    scheduled_for: str | None = None


@router.post("/schedules/{schedule_id}/trigger")
async def trigger_schedule(
    schedule_id: str,
    request: Request,
    payload: TriggerBody | None = None,
    x_orbit_internal: str | None = Header(default=None, alias="X-Orbit-Internal"),
) -> dict[str, Any]:
    rt = get_rt(request)
    expected = rt.settings.internal_token
    if not expected or not x_orbit_internal or not hmac.compare_digest(x_orbit_internal, expected):
        raise OrbitError(ErrorCode.UNAUTHORIZED, "Invalid internal trigger token.")
    result = await rt.scheduler.trigger_internal(schedule_id, triggered_by="sprite_automation")
    return result
