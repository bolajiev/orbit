from __future__ import annotations

import json

from tests.helpers import (
    StubServer,
    make_settings,
    register_user,
    run_app,
    start_task,
    wait_task,
)


def test_custom_connector_discovery_test_endpoint_and_read_only_tool(tmp_path):
    with StubServer() as stub:
        stub.route(
            "GET",
            "/gateway/list",
            {
                "connections": [
                    {
                        "id": "conn_custom",
                        "provider": "custom_api",
                        "provider_account_id": "fly-machines",
                        "provider_account_name": "fly-machines",
                        "display_name": "fly-machines",
                        "gateway_base_url": stub.base_url + "/gateway/custom_api/conn_custom",
                        "provider_info": {
                            "base_api_url": "https://api.machines.dev/v1",
                            "test_url": "https://api.machines.dev/v1/apps/demo/machines",
                            "description": "Fly.io Machines API (test)",
                            "auth_method": "header",
                        },
                        "access_policy": {
                            "name_prefix": "demo",
                            "allowed_endpoints": ["/apps/demo/machines"],
                        },
                        "usage_snippet": "GET <gateway>/apps/demo/machines",
                    }
                ],
                "restricted": [],
                "available": [{"provider": "box", "name": "box", "setup_url": "https://fly.io/app/connectors"}],
            },
        )
        stub.route(
            "GET",
            "/gateway/custom_api/conn_custom/apps/demo/machines",
            [
                {"id": "m1", "state": "started", "region": "fra", "config": {"env": {"SECRET": "should-not-leak"}}},
                {"id": "m2", "state": "stopped", "region": "fra", "config": {"env": {"SECRET": "should-not-leak"}}},
            ],
        )
        settings = make_settings(tmp_path, connector_list_url=stub.base_url + "/gateway/list")
        with run_app(settings) as (client, app):
            auth = register_user(client, email="custom-connector@example.com")
            r = client.get("/api/integrations")
            assert r.status_code == 200
            data = r.json()
            assert data["mode"] == "sprites_gateway"
            conn = data["connections"][0]
            assert conn["name"] == "fly-machines" and conn["provider"] == "custom_api"
            assert conn["display_name"] == "fly-machines"
            assert conn["custom_test_path"] == "/apps/demo/machines"
            assert "Fly.io Machines API" in conn["capabilities"][0]

            # Integration test endpoint uses the configured read-only test path.
            r = client.post("/api/integrations/fly-machines/test", headers=auth["headers"])
            assert r.status_code == 200, r.text
            result = r.json()
            assert result["connector"] == "fly-machines" and result["upstream_status"] == 200
            assert result["request"]["path"] == "/apps/demo/machines"
            assert "custom api items=2" in result["detail"]
            reqs = [req for req in stub.requests if req["path"].endswith("/apps/demo/machines")]
            assert reqs and "authorization" not in reqs[0]["headers"] and "cookie" not in reqs[0]["headers"]
            checks = client.get("/api/integrations").json()["last_checks"]
            assert checks["fly-machines"]["status"] == "ok" and checks["fly-machines"]["upstream_status"] == 200

            # Task asks Orbit to query the connected custom connector through the gateway.
            task = start_task(
                client,
                auth,
                "Query the connected fly-machines service through the Sprites connector and list its machines.",
            )
            done = wait_task(client, task["id"], timeout=15)
            assert done["status"] == "completed", done.get("error_message")
            assert [s["tool_name"] for s in done["steps"]] == ["memory.search", "connector.read"]
            read_step = done["steps"][1]
            assert read_step["status"] == "completed"
            res = read_step["result"]
            assert res["connector"] == "fly-machines" and res["provider"] == "custom_api"
            assert res["upstream_status"] == 200 and res["item_count"] == 2
            assert [i["state"] for i in res["items"]] == ["started", "stopped"]
            assert "SECRET" not in json.dumps(res) and "should-not-leak" not in json.dumps(res)
            assert "read 2 items from fly-machines" in done["result_summary"].lower()
            events = client.get(f"/api/tasks/{task['id']}/events/history").json()["events"]
            tool_done = [
                e for e in events
                if e["event_type"] == "task.tool.completed" and e["payload"].get("tool") == "connector.read"
            ]
            assert tool_done and tool_done[0]["payload"]["connector"] == "fly-machines"
            assert tool_done[0]["payload"]["upstream_status"] == 200
