"""Agent status and public health routes."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request

from ...utils import truncate, utcnow_iso
from ..dependencies import get_current_user, get_rt

health_router = APIRouter(prefix="/api", tags=["health"])
agent_router = APIRouter(prefix="/api/agent", tags=["agent"])


@health_router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    rt = get_rt(request)
    return {"status": "ok", "version": rt.settings.version, "time": utcnow_iso()}


@agent_router.get("/status")
async def agent_status(
    request: Request, current: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    rt = get_rt(request)
    counts = rt.repo.task_counts(current["id"])
    running = counts.get("running", 0) + counts.get("retrying", 0) + counts.get("planning", 0)
    snapshot = await rt.connector_discovery.refresh(force=False)
    schedules = rt.repo.list_schedules(current["id"])
    enabled_schedules = [s for s in schedules if s.get("enabled")]
    automation_registered = [s for s in schedules if s.get("automation_status") == "registered"]
    completed, _ = rt.repo.list_tasks(
        current["id"], status="completed", sort="updated_desc", limit=1
    )
    last_success = None
    if completed:
        t = completed[0]
        last_success = {
            "task_id": t["id"],
            "objective": truncate(t["objective"], 180),
            "completed_at": t.get("completed_at"),
            "result_summary": truncate(t.get("result_summary") or "", 260),
        }
    active_tasks, _ = rt.repo.list_tasks(current["id"], limit=50)
    visible_active = [
        {"id": t["id"], "status": t["status"], "objective": truncate(t["objective"], 140)}
        for t in active_tasks
        if t["status"] in ("planning", "running", "retrying", "awaiting_approval")
    ]
    connected_names = [c.get("name") for c in snapshot.get("connections", [])]
    connector_health = {
        "mode": snapshot["mode"],
        "source": snapshot.get("source"),
        "checked_at": snapshot["checked_at"],
        "connected": connected_names,
        "restricted": [c.get("name") for c in snapshot.get("restricted", [])],
        "available": [c.get("name") for c in snapshot.get("available", [])],
        "error": truncate(str(snapshot.get("error") or ""), 240) or None,
        "status": "connected" if connected_names else ("gateway_ready" if snapshot["mode"] == "sprites_gateway" else "unavailable"),
    }
    return {
        "runtime_status": "online",
        "version": rt.settings.version,
        "time": utcnow_iso(),
        "current_task_count": running,
        "queue_count": counts.get("queued", 0),
        "active_tasks": visible_active[:8],
        "task_counts": counts,
        "last_successful_execution": last_success,
        "connector_health": connector_health,
        "connector_gateway": snapshot["mode"],
        "scheduler": {
            "enabled_schedules": len(enabled_schedules),
            "total_schedules": len(schedules),
            "sprite_automations_registered": len(automation_registered),
            "local_scheduler_enabled": bool(rt.settings.enable_local_scheduler),
            "sprite_automations_configured": bool(rt.settings.sprites_token and rt.settings.sprite_name),
        },
        "settings": rt.settings.public_summary(),
    }
