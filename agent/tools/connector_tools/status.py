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


async def connector_read(ctx, args) -> dict[str, Any]:  # noqa: ANN001
    """Read-only GET against a custom API connector's configured test endpoint."""
    from ...errors import ErrorCode, ToolError

    entry = await ctx.connector_discovery.require_connected(args.connector)
    provider = entry.get("provider")
    allowed_path = entry.get("custom_test_path")
    if provider != "custom_api" or not allowed_path:
        raise ToolError(
            ErrorCode.TOOL_ARGUMENT_INVALID,
            "connector.read is only enabled for connected custom API connectors with a read-only test endpoint.",
            retryable=False,
        )
    if args.path != allowed_path:
        raise ToolError(
            ErrorCode.TOOL_ARGUMENT_INVALID,
            f"Only the connector's configured read-only endpoint ({allowed_path}) may be requested.",
            retryable=False,
        )
    resp = await ctx.connector_client.request(entry, "GET", allowed_path)
    ctx.connector_client.raise_for_status(resp, entry.get("name") or args.connector)
    data = resp.get("data")
    safe_keys = ("id", "name", "state", "status", "region", "app_id", "created_at", "updated_at")
    items: list[dict[str, Any]] = []
    fields: list[str] = []
    item_count: int | None = None
    if isinstance(data, list):
        item_count = len(data)
        for item in data[:20]:
            if isinstance(item, dict):
                items.append({k: item.get(k) for k in safe_keys if k in item})
    elif isinstance(data, dict):
        fields = sorted(str(k) for k in list(data.keys())[:40])
        item_count = len(data.get("items")) if isinstance(data.get("items"), list) else None
    return {
        "connector": entry.get("name"),
        "provider": "custom_api",
        "source": "sprites_connector_gateway",
        "operation": "read_custom",
        "request": {"method": "GET", "path": allowed_path},
        "upstream_status": resp.get("status_code"),
        "latency_ms": resp.get("latency_ms"),
        "retrieved_at": resp.get("retrieved_at"),
        "item_count": item_count,
        "items": items,
        "fields": fields,
    }
