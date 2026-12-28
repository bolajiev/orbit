"""Schedule creation tool handler."""
from __future__ import annotations

from typing import Any

from .context import ToolContext
from .schemas import ScheduleCreateArgs


async def schedule_create(ctx: ToolContext, args: ScheduleCreateArgs) -> dict[str, Any]:
    schedule = await ctx.scheduler.create_schedule(
        user_id=ctx.user_id,
        template={
            "objective": args.objective,
            "project_id": ctx.project_id,
            "execution_mode": "autonomous",
        },
        expression=args.schedule_expression,
        timezone_name=args.timezone,
        name=args.name,
    )
    return {
        "schedule_id": schedule["id"],
        "name": schedule.get("name"),
        "objective": args.objective,
        "schedule_expression": schedule["schedule_expression"],
        "timezone": schedule["timezone"],
        "kind": schedule["kind"],
        "enabled": schedule["enabled"],
        "next_run_at": schedule.get("next_run_at"),
        "automation_status": schedule.get("automation_status"),
        "automation_detail": schedule.get("automation_detail"),
        "created_at": schedule["created_at"],
    }
