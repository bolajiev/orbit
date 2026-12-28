"""HTTP client for a discovered Sprites Connector gateway.

Key rules:
* Gateway base URL always comes from discovery, never hard-coded or invented.
* No Authorization header is ever added by Orbit; the gateway authenticates
  the calling Sprite and injects the stored provider credential.
* Request/response logs and normalized results never include credentials.
"""
from __future__ import annotations

import logging
import time
from typing import Any
from urllib.parse import urlparse

import httpx

from ..errors import ErrorCode, ToolError
from ..utils import redact_text, truncate

log = logging.getLogger("orbit.connector_client")

SAFE_HEADERS = {"Accept", "Content-Type", "User-Agent"}
SUCCESS_HEADERS = {"content-type", "x-ratelimit-remaining", "x-ratelimit-reset", "retry-after"}


class ConnectorClient:
    def __init__(self, settings: Any) -> None:
        self.settings = settings

    @staticmethod
    def validate_path(path: str) -> str:
        if not isinstance(path, str) or not path.startswith("/"):
            raise ToolError(ErrorCode.TOOL_ARGUMENT_INVALID, "Connector path must start with '/'.")
        if len(path) > 600:
            raise ToolError(ErrorCode.TOOL_ARGUMENT_INVALID, "Connector path is too long.")
        if "//" in path or ".." in path or "\\" in path or "://" in path:
            raise ToolError(ErrorCode.TOOL_ARGUMENT_INVALID, "Connector path is not allowed.")
        if any(ord(c) < 32 for c in path):
            raise ToolError(ErrorCode.TOOL_ARGUMENT_INVALID, "Connector path contains control characters.")
        return path

    @staticmethod
    def build_url(gateway_base_url: str, path: str) -> str:
        base = urlparse(gateway_base_url)
        if base.scheme not in ("http", "https") or not base.hostname:
            raise ToolError(ErrorCode.CONNECTOR_UNAVAILABLE, "Connector gateway URL is invalid.")
        if base.username or base.password:
            raise ToolError(ErrorCode.CONNECTOR_UNAVAILABLE, "Connector gateway URL is invalid.")
        safe_path = ConnectorClient.validate_path(path)
        return gateway_base_url.rstrip("/") + safe_path

    async def request(
        self,
        connector: dict[str, Any],
        method: str,
        path: str,
        *,
        json_body: Any = None,
        params: dict[str, Any] | None = None,
        content: bytes | None = None,
        form_data: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        gateway = connector.get("gateway_base_url")
        if not gateway:
            raise ToolError(
                ErrorCode.CONNECTOR_UNAVAILABLE,
                "The connector has no gateway URL. Connect it inside a Sprite first.",
            )
        method = method.upper()
        if method not in ("GET", "POST", "PUT", "PATCH", "DELETE"):
            raise ToolError(ErrorCode.TOOL_ARGUMENT_INVALID, "Unsupported connector HTTP method.")
        url = self.build_url(gateway, path)
        safe_headers = {"User-Agent": "Orbit/1.0"}
        if headers:
            for k, v in headers.items():
                if k in SAFE_HEADERS:
                    safe_headers[k] = str(v)[:200]
        if files is None and json_body is not None:
            safe_headers.setdefault("Accept", "application/json")
        timeout_s = float(timeout or self.settings.connector_timeout_seconds)
        started = time.monotonic()
        from datetime import datetime, timezone

        retrieved_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(timeout_s, connect=min(10.0, timeout_s)),
                follow_redirects=False,
                trust_env=False,
            ) as client:
                resp = await client.request(
                    method,
                    url,
                    params=params,
                    json=json_body,
                    content=content,
                    data=form_data,
                    files=files,
                    headers=safe_headers,
                )
        except httpx.TimeoutException as exc:
            raise ToolError(
                ErrorCode.CONNECTOR_UNAVAILABLE,
                f"The {connector.get('display_name', connector.get('name', 'connector'))} gateway timed out.",
                retryable=True,
            ) from exc
        except httpx.HTTPError as exc:
            raise ToolError(
                ErrorCode.CONNECTOR_UNAVAILABLE,
                "The connected service is currently unavailable.",
                retryable=True,
            ) from exc
        latency_ms = int((time.monotonic() - started) * 1000)
        parsed: Any = None
        text_excerpt = ""
        content_type = resp.headers.get("content-type", "")
        if resp.content:
            if "json" in content_type.lower():
                try:
                    parsed = resp.json()
                except ValueError:
                    parsed = None
            if parsed is None:
                text_excerpt = redact_text(
                    resp.text[:2000] if resp.text else "", limit=800
                )
        safe_response_headers = {
            k.lower(): truncate(v, 120)
            for k, v in resp.headers.items()
            if k.lower() in SUCCESS_HEADERS
        }
        return {
            "ok": 200 <= resp.status_code < 300,
            "status_code": resp.status_code,
            "data": parsed,
            "text_excerpt": text_excerpt,
            "headers": safe_response_headers,
            "latency_ms": latency_ms,
            "method": method,
            "path": path,
            "upstream_status": resp.status_code,
            "retrieved_at": retrieved_at,
            "connector": connector.get("name"),
        }

    @staticmethod
    def raise_for_status(response: dict[str, Any], connector_name: str) -> None:
        status = int(response.get("status_code", 0))
        if 200 <= status < 300:
            return
        detail = response.get("text_excerpt") or ""
        safe_detail = truncate(redact_text(detail, limit=300), 300)
        if status in (401, 403):
            message = (
                f"The {connector_name} connector request was denied (HTTP {status})."
                + (f" {safe_detail}" if safe_detail else "")
            )
            raise ToolError(
                ErrorCode.CONNECTOR_PERMISSION_DENIED,
                message,
                retryable=False,
                details={"upstream_status": status, "connector": connector_name},
            )
        if status == 404:
            raise ToolError(
                ErrorCode.TOOL_FAILED,
                f"The connected service returned HTTP 404 for that resource.",
                retryable=False,
                details={"upstream_status": status, "connector": connector_name},
            )
        if status == 429 or status >= 500:
            raise ToolError(
                ErrorCode.CONNECTOR_UNAVAILABLE,
                f"The connected service is temporarily unavailable (HTTP {status}).",
                retryable=True,
                details={"upstream_status": status, "connector": connector_name},
            )
        raise ToolError(
            ErrorCode.TOOL_FAILED,
            f"The connected service rejected the request (HTTP {status})."
            + (f" {safe_detail}" if safe_detail else ""),
            retryable=False,
            details={"upstream_status": status, "connector": connector_name},
        )
