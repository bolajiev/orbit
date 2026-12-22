"""Sprites Connector discovery.

Inside a Sprites 2 Sprite the gateway list is available at
``http://sprite.internal/v1/gateway/list`` (the same list printed by
``sprite-env connectors list``).  We never invent gateway URLs or fabricate a
connected state: when no gateway is reachable (for example a plain dev VM),
the snapshot truthfully reports ``mode = "unavailable"``.
"""
from __future__ import annotations

import asyncio
import json
import logging
import shutil
from typing import Any
from urllib.parse import urlparse

import httpx

from ..errors import ErrorCode, OrbitError
from ..utils import redact_text, truncate, utcnow_iso

log = logging.getLogger("orbit.connectors")

SPRITES2_LIST_URL = "http://sprite.internal/v1/gateway/list"

DISPLAY_NAMES = {
    "github": "GitHub",
    "box": "Box",
    "openrouter": "OpenRouter",
    "custom_api": "Custom API",
}

PROVIDER_TOOLS = {
    "github": ["github.get_repo_activity", "github.create_issue"],
    "box": ["box.list_folder", "box.upload_report"],
    "openrouter": [],
    "custom_api": [],
}

PROVIDER_CAPABILITIES = {
    "github": [
        "Read repository metadata, issues and recent activity",
        "Open an issue after explicit user approval",
    ],
    "box": [
        "List folder items",
        "Upload generated Orbit reports to a folder after explicit user approval",
    ],
    "openrouter": ["Managed model catalog access through the Sprites gateway"],
    "custom_api": ["Invoke an approved token-authenticated HTTP API"],
}


def _safe_url(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = urlparse(value)
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None
    if parsed.username or parsed.password:
        return None
    # Query/fragment on a gateway base URL are not expected; drop them.
    clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")
    return clean[:500]


def _normalize_provider(entry: dict[str, Any]) -> str:
    nested = entry.get("connector") if isinstance(entry.get("connector"), dict) else {}
    for source in (entry, nested):
        for key in ("provider", "name", "id", "connector_id"):
            val = source.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip().lower()
    return "unknown"


def _normalize_entry(
    raw: dict[str, Any], *, default_status: str, sprite_name: str | None = None
) -> dict[str, Any]:
    nested = raw.get("connector") if isinstance(raw.get("connector"), dict) else {}
    merged: dict[str, Any] = {**nested, **raw}
    provider = _normalize_provider(raw)
    provider_info = merged.get("provider_info") if isinstance(merged.get("provider_info"), dict) else {}
    account_name = str(
        merged.get("provider_account_name") or merged.get("provider_account_id") or ""
    ).strip()
    if provider == "custom_api":
        name = str(merged.get("name") or account_name or merged.get("display_name") or provider).strip().lower()
        display_name = account_name or str(merged.get("display_name") or "Custom API")
    else:
        name = str(merged.get("name") or provider).strip().lower()
        display_name = DISPLAY_NAMES.get(provider, provider.replace("_", " ").title())
    if name == "unknown":
        name = provider
    connection_id = str(
        merged.get("connection_id") or merged.get("id") or nested.get("connection_id") or ""
    )
    status = default_status
    match = raw.get("match")
    if isinstance(match, str) and match in ("connected", "restricted", "available", "none"):
        status = match
    gateway = _safe_url(merged.get("gateway_base_url"))
    if status == "connected" and not gateway:
        # A connection without a valid gateway URL cannot be used; report the
        # truthful policy problem rather than inventing an endpoint.
        status = "restricted"
    scopes = merged.get("scopes") or merged.get("scopes_granted") or []
    if not isinstance(scopes, list):
        scopes = []
    scopes = [str(s)[:80] for s in scopes[:30]]
    base_url = _safe_url(provider_info.get("base_api_url"))
    test_url = _safe_url(provider_info.get("test_url"))
    custom_test_path: str | None = None
    if provider == "custom_api" and base_url and test_url:
        prefix = base_url.rstrip("/") + "/"
        if test_url.startswith(prefix):
            candidate = "/" + test_url[len(prefix):]
            if "?" not in candidate and ".." not in candidate and len(candidate) <= 500:
                custom_test_path = candidate
    description = truncate(str(provider_info.get("description") or merged.get("description") or ""), 240)
    capabilities = list(PROVIDER_CAPABILITIES.get(provider, PROVIDER_CAPABILITIES["custom_api"]))
    if provider == "custom_api" and description:
        capabilities = [description, "Read-only GET through the discovery-provided gateway URL"]
    item: dict[str, Any] = {
        "name": name,
        "provider": provider,
        "display_name": display_name,
        "connection_id": connection_id[:100] or None,
        "provider_account_name": account_name or None,
        "status": status,
        "gateway_base_url": gateway if status == "connected" else None,
        "usage_snippet": truncate(str(merged.get("usage_snippet") or ""), 500) or None,
        "setup_url": _safe_url(merged.get("setup_url")),
        "manage_url": _safe_url(merged.get("manage_url")),
        "access_reason": truncate(str(merged.get("access_reason") or ""), 300) or None,
        "request_scopes_url": _safe_url(merged.get("request_scopes_url")),
        "scopes": scopes,
        "capabilities": capabilities,
        "supported_tools": PROVIDER_TOOLS.get(provider, []),
        "next_step": truncate(str(raw.get("next_step") or ""), 400) or None,
        "custom_test_path": custom_test_path,
        "description": description or None,
        "upstream_host": truncate(str(merged.get("upstream_host") or ""), 120) or None,
    }
    if sprite_name:
        item["sprite_name"] = sprite_name
    return item


def _parse_gateway_payload(payload: Any) -> tuple[list[dict], list[dict], list[dict]]:
    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        payload = payload["data"]
    if isinstance(payload, list):
        return [_normalize_entry(x, default_status="connected") for x in payload if isinstance(x, dict)], [], []
    if not isinstance(payload, dict):
        return [], [], []
    if any(k in payload for k in ("connections", "restricted", "available")):
        connections: list[dict] = []
        restricted = [
            _normalize_entry(x, default_status="restricted")
            for x in payload.get("restricted", [])
            if isinstance(x, dict)
        ]
        available = [
            _normalize_entry(x, default_status="available")
            for x in payload.get("available", [])
            if isinstance(x, dict)
        ]
        for x in payload.get("connections", []):
            if not isinstance(x, dict):
                continue
            entry = _normalize_entry(x, default_status="connected")
            if entry["status"] == "connected":
                connections.append(entry)
            elif entry["status"] == "restricted":
                restricted.append(entry)
            else:
                available.append(entry)
        return connections, restricted, available
    if "match" in payload or "connector" in payload:
        status = payload.get("match") if payload.get("match") in (
            "connected",
            "restricted",
            "available",
            "none",
        ) else "restricted"
        if status == "none":
            return [], [], []
        entry = _normalize_entry(payload, default_status=status)
        return (
            [entry] if entry["status"] == "connected" else [],
            [entry] if entry["status"] == "restricted" else [],
            [entry] if entry["status"] == "available" else [],
        )
    return [], [], []


class ConnectorDiscovery:
    def __init__(self, settings: Any) -> None:
        self.settings = settings
        self._snapshot: dict[str, Any] | None = None
        self._lock = asyncio.Lock()

    def _unavailable(self, error: str, *, source: str | None = None) -> dict[str, Any]:
        return {
            "mode": "unavailable",
            "source": source,
            "checked_at": utcnow_iso(),
            "connections": [],
            "restricted": [],
            "available": [],
            "error": error,
            "runtime": "sprites" if source == "sprite.internal" else "unknown",
        }

    async def refresh(self, *, force: bool = False, max_age_seconds: float = 8.0) -> dict[str, Any]:
        async with self._lock:
            if not force and self._snapshot is not None:
                snap = self._snapshot
                age = 0.0
                try:
                    from datetime import datetime, timezone

                    checked = datetime.strptime(snap["checked_at"], "%Y-%m-%dT%H:%M:%SZ").replace(
                        tzinfo=timezone.utc
                    )
                    age = (datetime.now(timezone.utc) - checked).total_seconds()
                except Exception:
                    age = 9999.0
                if age < max_age_seconds:
                    return snap
            self._snapshot = await self._discover()
            return self._snapshot

    async def _discover(self) -> dict[str, Any]:
        candidates: list[str] = []
        if self.settings.connector_list_url:
            candidates.append(self.settings.connector_list_url)
        else:
            candidates.append(SPRITES2_LIST_URL)

        last_error = ""
        for url in candidates:
            try:
                timeout = httpx.Timeout(
                    4.0 if not self.settings.connector_list_url else 15.0,
                    connect=2.0 if not self.settings.connector_list_url else 10.0,
                )
                async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
                    resp = await client.get(url, headers={"Accept": "application/json", "User-Agent": "Orbit/1.0"})
                if resp.status_code >= 400:
                    last_error = f"Connector gateway list returned HTTP {resp.status_code}."
                    continue
                payload = resp.json()
                connections, restricted, available = _parse_gateway_payload(payload)
                source = "configured_url" if self.settings.connector_list_url else "sprite.internal"
                return {
                    "mode": "sprites_gateway",
                    "source": source,
                    "checked_at": utcnow_iso(),
                    "connections": connections,
                    "restricted": restricted,
                    "available": available,
                    "error": None,
                    "runtime": "sprites" if source == "sprite.internal" else "configured",
                }
            except (httpx.HTTPError, ValueError, OSError) as exc:
                last_error = f"Connector gateway list unreachable ({type(exc).__name__})."

        # Fall back to the sprite-env CLI when the local HTTP gateway isn't available.
        cli = shutil.which("sprite-env")
        if cli and not self.settings.connector_list_url:
            try:
                proc = await asyncio.create_subprocess_exec(
                    cli,
                    "connectors",
                    "list",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                try:
                    stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=8.0)
                except asyncio.TimeoutError:
                    proc.kill()
                    stdout = b""
                if proc.returncode == 0 and stdout:
                    payload = json.loads(stdout.decode("utf-8", errors="replace"))
                    connections, restricted, available = _parse_gateway_payload(payload)
                    return {
                        "mode": "sprites_gateway",
                        "source": "sprite-env-cli",
                        "checked_at": utcnow_iso(),
                        "connections": connections,
                        "restricted": restricted,
                        "available": available,
                        "error": None,
                        "runtime": "sprites",
                    }
            except Exception as exc:  # pragma: no cover - defensive
                last_error = f"sprite-env connectors list failed ({type(exc).__name__})."

        return self._unavailable(
            "No Sprites connector gateway is reachable from this environment. "
            "Run Orbit inside a Sprite (http://sprite.internal/v1/gateway/list) "
            "or configure ORBIT_CONNECTOR_LIST_URL for a compatible gateway.",
            source="sprite.internal",
        )

    async def find(self, provider: str) -> dict[str, Any]:
        key = provider.strip().lower()
        snap = await self.refresh(force=False)
        entries = snap["connections"] + snap["restricted"] + snap["available"]
        matches = [
            e
            for e in entries
            if key in (
                e["name"],
                e["provider"],
                e.get("connection_id") or "",
                e.get("provider_account_name") or "",
            )
            or (key and key in e["provider"])
        ]
        if matches:
            # Prefer connected, then restricted, then available.
            order = {"connected": 0, "restricted": 1, "available": 2}
            matches.sort(key=lambda e: order.get(e["status"], 3))
            best = dict(matches[0])
            best["match"] = best["status"]
            best["candidates"] = [m["name"] for m in matches[:5]]
            return best
        if snap["mode"] == "unavailable":
            return {
                "name": key,
                "provider": key,
                "display_name": DISPLAY_NAMES.get(key, key.title()),
                "status": "none",
                "match": "none",
                "gateway_base_url": None,
                "capabilities": PROVIDER_CAPABILITIES.get(key, []),
                "supported_tools": PROVIDER_TOOLS.get(key, []),
                "next_step": snap["error"],
                "candidates": [],
                "source": snap["source"],
                "checked_at": snap["checked_at"],
            }
        return {
            "name": key,
            "provider": key,
            "display_name": DISPLAY_NAMES.get(key, key.title()),
            "status": "none",
            "match": "none",
            "gateway_base_url": None,
            "capabilities": PROVIDER_CAPABILITIES.get(key, []),
            "supported_tools": PROVIDER_TOOLS.get(key, []),
            "next_step": "No connector matches that provider. Ask an organization admin to add it in the Sprites dashboard.",
            "candidates": [],
            "source": snap["source"],
            "checked_at": snap["checked_at"],
        }

    async def require_connected(self, provider: str) -> dict[str, Any]:
        entry = await self.find(provider)
        status = entry.get("status")
        if status == "connected":
            return entry
        if status == "restricted":
            raise OrbitError(
                ErrorCode.CONNECTOR_PERMISSION_DENIED,
                f"The {provider} connector exists but its access policy does not allow this Sprite. "
                + (entry.get("access_reason") or "Ask an organization admin to review the access policy."),
                retryable=False,
            )
        if status == "available":
            raise OrbitError(
                ErrorCode.CONNECTOR_UNAVAILABLE,
                f"The {provider} connector is available but not connected yet. "
                + (entry.get("next_step") or "Ask an organization admin to finish setup."),
                retryable=False,
            )
        raise OrbitError(
            ErrorCode.CONNECTOR_UNAVAILABLE,
            f"No connected {provider} connector is available. "
            + (entry.get("next_step") or "Set up the connector in the Sprites dashboard."),
            retryable=False,
        )

    async def public_snapshot(self, *, force: bool = False) -> dict[str, Any]:
        snap = await self.refresh(force=force)
        return snap
