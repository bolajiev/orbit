"""Connector discovery status tool (truthful; never fabricates a connected state)."""
from __future__ import annotations

from typing import Any

from ..context import ToolContext
from ..schemas import ConnectorStatusArgs


async def connector_status(ctx: ToolContext, args: ConnectorStatusArgs) -> dict[str, Any]:
    snap = await ctx.connector_discovery.refresh(force=True)
    if args.name:
        entry = await ctx.connector_discovery.find(args.name)
        return {
            "mode": snap["mode"],
            "checked_at": snap["checked_at"],
            "connector": {
                "name": entry.get("name"),
                "provider": entry.get("provider"),
                "status": entry.get("status"),
                "capabilities": entry.get("capabilities", []),
                "supported_tools": entry.get("supported_tools", []),
                "next_step": entry.get("next_step"),
                "access_reason": entry.get("access_reason"),
            },
            "gateway_available": snap["mode"] == "sprites_gateway" and entry.get("status") == "connected",
            "error": snap.get("error"),
        }
    return {
        "mode": snap["mode"],
        "source": snap.get("source"),
        "checked_at": snap["checked_at"],
        "connected": [
            {
                "name": c.get("name"),
                "provider": c.get("provider"),
                "status": c.get("status"),
                "capabilities": c.get("capabilities", []),
                "supported_tools": c.get("supported_tools", []),
            }
            for c in snap.get("connections", [])
        ],
        "restricted": [
            {
                "name": c.get("name"),
                "provider": c.get("provider"),
                "status": c.get("status"),
                "access_reason": c.get("access_reason"),
            }
            for c in snap.get("restricted", [])
        ],
        "available": [
            {
                "name": c.get("name"),
                "provider": c.get("provider"),
                "status": c.get("status"),
                "next_step": c.get("next_step"),
            }
            for c in snap.get("available", [])
        ],
        "error": snap.get("error"),
    }
