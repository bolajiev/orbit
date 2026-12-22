from __future__ import annotations

import asyncio
import json

import pytest

from agent.errors import ErrorCode, OrbitError, ToolError
from agent.integrations.connector_client import ConnectorClient
from agent.integrations.connector_discovery import (
    ConnectorDiscovery,
    _normalize_entry,
    _parse_gateway_payload,
)
from tests.helpers import StubServer, make_settings


def test_parse_gateway_payload_normalizes_and_strips_credentials():
    payload = {
        "connections": [
            {
                "id": "conn_1",
                "provider": "github",
                "name": "GitHub Main",
                "gateway_base_url": "https://sprite.internal/v1/gateway/github/conn_1?token=secret",
                "usage_snippet": "GET <gateway>/repos/{owner}/{repo}",
                "access_token": "should-not-leak",
                "scopes": ["repo"],
            },
            {
                "id": "conn_bad",
                "provider": "box",
                "name": "box",
                "gateway_base_url": "ftp://user:pass@evil.example/x",
            },
        ],
        "restricted": [{"provider": "openrouter", "name": "openrouter", "access_reason": "Denied by policy"}],
        "available": [{"provider": "slack", "name": "slack", "setup_url": "https://fly.io/app/connectors"}],
    }
    connections, restricted, available = _parse_gateway_payload(payload)
    assert len(connections) == 1
    gh = connections[0]
    assert gh["provider"] == "github" and gh["status"] == "connected"
    assert gh["gateway_base_url"] == "https://sprite.internal/v1/gateway/github/conn_1"
    assert "should-not-leak" not in json.dumps(gh)
    assert "token=" not in gh["gateway_base_url"]
    # Invalid gateway URL cannot be treated as connected; reported restricted instead.
    assert all(c["name"] != "box" for c in connections)
    assert any(r["provider"] == "openrouter" and r["status"] == "restricted" for r in restricted)
    assert any(r["provider"] == "box" and r["status"] == "restricted" for r in restricted)
    assert any(a["provider"] == "slack" and a["status"] == "available" for a in available)

    none_entry = _parse_gateway_payload({"match": "none", "next_step": "Add a connector"})
    assert none_entry == ([], [], [])


def test_connector_client_rejects_unsafe_paths_and_headers():
    client = ConnectorClient(make_settings(__import__("pathlib").Path("/tmp")))
    for bad in ["", "repos/x", "//evil.example/x", "/repos/../admin", "/repos\\x", "/a://b", "/x\x00y"]:
        with pytest.raises(ToolError) as exc:
            client.validate_path(bad)
        assert exc.value.code == ErrorCode.TOOL_ARGUMENT_INVALID
    assert client.validate_path("/repos/acme/robot/issues") == "/repos/acme/robot/issues"
    assert (
        client.build_url("http://sprite.internal/v1/gateway/github/conn_1", "/repos/a/b")
        == "http://sprite.internal/v1/gateway/github/conn_1/repos/a/b"
    )
    with pytest.raises(ToolError):
        client.build_url("http://user:pass@sprite.internal/gw", "/x")
    with pytest.raises(ToolError):
        client.build_url("file:///etc/passwd", "/x")


def test_discovery_unreachable_reports_truthful_unavailable(tmp_path):
    settings = make_settings(tmp_path, connector_list_url="http://127.0.0.1:9/gateway/list", connector_timeout_seconds=2)
    discovery = ConnectorDiscovery(settings)
    snap = asyncio.run(discovery.refresh(force=True))
    assert snap["mode"] == "unavailable"
    assert snap["connections"] == [] and snap["restricted"] == [] and snap["available"] == []
    assert "No Sprites connector gateway is reachable" in snap["error"]
    entry = asyncio.run(discovery.find("github"))
    assert entry["status"] == "none" and entry["match"] == "none"
    with pytest.raises(OrbitError) as exc:
        asyncio.run(discovery.require_connected("github"))
    assert exc.value.code == ErrorCode.CONNECTOR_UNAVAILABLE and exc.value.retryable is False


def test_discovery_with_gateway_stub_counts_and_redaction(tmp_path):
    with StubServer() as stub:
        stub.route(
            "GET",
            "/gateway/list",
            {
                "connections": [
                    {
                        "id": "c1",
                        "provider": "github",
                        "name": "github",
                        "gateway_base_url": stub.base_url + "/gw/github/c1",
                        "usage_snippet": "GET <gateway>/repos/{owner}/{repo}",
                    }
                ],
                "restricted": [{"provider": "box", "name": "box", "access_reason": "Policy denies this Sprite"}],
                "available": [{"provider": "openrouter", "name": "openrouter", "next_step": "Connect in dashboard"}],
            },
        )
        settings = make_settings(tmp_path, connector_list_url=stub.base_url + "/gateway/list")
        discovery = ConnectorDiscovery(settings)
        snap = asyncio.run(discovery.refresh(force=True))
        assert snap["mode"] == "sprites_gateway" and snap["source"] == "configured_url"
        assert [c["name"] for c in snap["connections"]] == ["github"]
        assert discovery.find and asyncio.run(discovery.find("github"))["match"] == "connected"
        restricted = asyncio.run(discovery.find("box"))
        assert restricted["match"] == "restricted"
        with pytest.raises(OrbitError) as exc:
            asyncio.run(discovery.require_connected("box"))
        assert exc.value.code == ErrorCode.CONNECTOR_PERMISSION_DENIED
        available = asyncio.run(discovery.find("openrouter"))
        assert available["match"] == "available"
        with pytest.raises(OrbitError) as exc:
            asyncio.run(discovery.require_connected("openrouter"))
        assert exc.value.code == ErrorCode.CONNECTOR_UNAVAILABLE
        assert "not connected yet" in exc.value.message
