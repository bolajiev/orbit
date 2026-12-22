"""Integration routes: discover Sprites Connectors and test permitted read operations."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from ...errors import ErrorCode, OrbitError, ToolError
from ...integrations.connector_discovery import PROVIDER_CAPABILITIES, PROVIDER_TOOLS
from ...utils import truncate
from ..dependencies import get_current_user, get_rt

log = logging.getLogger("orbit.api.integrations")

router = APIRouter(prefix="/api/integrations", tags=["integrations"])

CATALOG = [
    {
        "name": "github",
        "display_name": "GitHub",
        "capabilities": PROVIDER_CAPABILITIES["github"],
        "supported_tools": PROVIDER_TOOLS["github"],
        "test_operation": "Read rate-limit metadata through the gateway",
    },
    {
        "name": "box",
        "display_name": "Box",
        "capabilities": PROVIDER_CAPABILITIES["box"],
        "supported_tools": PROVIDER_TOOLS["box"],
        "test_operation": "List one item from Box folder 0",
    },
    {
        "name": "openrouter",
        "display_name": "OpenRouter",
        "capabilities": PROVIDER_CAPABILITIES["openrouter"],
        "supported_tools": PROVIDER_TOOLS["openrouter"],
        "test_operation": "Read the model catalog through the gateway",
    },
]

TEST_REQUESTS: dict[str, tuple[str, dict[str, Any]]] = {
    "github": ("/rate_limit", {}),
    "box": ("/2.0/folders/0/items", {"fields": "id,name,type", "limit": 1}),
    "openrouter": ("/models", {}),
}


class ConnectorTestResponse(BaseModel):
    connector: str
    status: str = "ok"
    detail: str
    upstream_status: int | None = None
    latency_ms: int | None = None
    retrieved_at: str | None = None
    response_shape: str | None = None


@router.get("")
async def list_integrations(
    request: Request, current: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    rt = get_rt(request)
    snapshot = await rt.connector_discovery.refresh(force=False)
    last_checks = rt.repo.latest_connector_checks(current["id"])
    safe_checks = {
        name: {
            "status": c["status"],
            "detail": c["detail"],
            "upstream_status": c.get("upstream_status"),
            "created_at": c["created_at"],
        }
        for name, c in last_checks.items()
    }
    return {
        "mode": snapshot["mode"],
        "source": snapshot.get("source"),
        "checked_at": snapshot["checked_at"],
        "error": snapshot.get("error"),
        "connections": snapshot.get("connections", []),
        "restricted": snapshot.get("restricted", []),
        "available": snapshot.get("available", []),
        "last_checks": safe_checks,
        "catalog": CATALOG,
        "setup_help": {
            "discovery_command": "sprite-env connectors find <provider>",
            "list_endpoint": "http://sprite.internal/v1/gateway/list",
            "note": "Connectors are managed in the Fly.io Sprites dashboard. Gateway URLs come from discovery; Orbit never stores provider credentials.",
        },
    }


@router.post("/{name}/test")
async def test_integration(
    name: str, request: Request, current: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    rt = get_rt(request)
    provider = name.strip().lower()
    if not provider or len(provider) > 40 or not all(c.isalnum() or c in "_-" for c in provider):
        raise OrbitError(ErrorCode.VALIDATION_ERROR, "Invalid connector name.")

    check_name = provider

    async def record(status: str, detail: str, upstream: int | None = None) -> None:
        rt.repo.add_connector_check(
            current["id"], check_name, status, truncate(detail, 300), upstream
        )

    try:
        entry = await rt.connector_discovery.require_connected(provider)
    except OrbitError as exc:
        await record("error", exc.message, None)
        raise
    check_name = entry.get("name") or provider
    actual_provider = entry.get("provider") or provider
    if actual_provider in TEST_REQUESTS:
        path, params = TEST_REQUESTS[actual_provider]
    elif actual_provider == "custom_api" and entry.get("custom_test_path"):
        path, params = str(entry["custom_test_path"]), {}
    else:
        message = f"No read-only test operation is defined for the '{check_name}' connector."
        await record("error", message, None)
        raise OrbitError(ErrorCode.TOOL_FAILED, message)
    try:
        resp = await rt.connector_client.request(entry, "GET", path, params=params)
        if not resp.get("ok"):
            rt.connector_client.raise_for_status(resp, actual_provider)
        data = resp.get("data")
        shape = ""
        if actual_provider == "github":
            if not isinstance(data, dict) or not ("resources" in data or "rate" in data):
                raise ToolError(ErrorCode.TOOL_FAILED, "GitHub test response could not be verified.", retryable=False)
            rate = data.get("rate") if isinstance(data.get("rate"), dict) else {}
            remaining = rate.get("remaining")
            shape = f"rate_limit remaining={remaining}" if remaining is not None else "rate_limit verified"
        elif actual_provider == "box":
            if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
                raise ToolError(ErrorCode.TOOL_FAILED, "Box test response could not be verified.", retryable=False)
            shape = f"folder listing entries={len(data.get('entries', []))}"
        elif actual_provider == "openrouter":
            models = data.get("data") if isinstance(data, dict) else data
            if not isinstance(models, list):
                raise ToolError(ErrorCode.TOOL_FAILED, "OpenRouter test response could not be verified.", retryable=False)
            shape = f"model catalog entries={len(models)}"
        elif actual_provider == "custom_api":
            if isinstance(data, list):
                shape = f"custom api items={len(data)}"
            elif isinstance(data, dict):
                shape = f"custom api fields={len(data)}"
            else:
                raise ToolError(ErrorCode.TOOL_FAILED, "Custom API test response could not be verified.", retryable=False)
        detail = f"{entry.get('display_name', check_name)} connector request succeeded (HTTP {resp.get('status_code')}; {shape})."
        await record("ok", detail, resp.get("status_code"))
        return {
            "connector": check_name,
            "status": "ok",
            "detail": detail,
            "upstream_status": resp.get("status_code"),
            "latency_ms": resp.get("latency_ms"),
            "retrieved_at": resp.get("retrieved_at"),
            "request": {"method": "GET", "path": path, "via": "sprites_connector_gateway"},
            "response_shape": shape,
        }
    except OrbitError as exc:
        upstream = None
        if exc.details and isinstance(exc.details, dict):
            upstream = exc.details.get("upstream_status")
        safe = truncate(f"{exc.message}", 300)
        await record("error", safe, upstream)
        raise
    except Exception as exc:
        log.error("Connector test failed provider=%s type=%s", check_name, type(exc).__name__)
        message = "The connector test failed unexpectedly."
        await record("error", message, None)
        raise OrbitError(ErrorCode.CONNECTOR_UNAVAILABLE, message, retryable=False)
