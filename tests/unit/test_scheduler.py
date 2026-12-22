from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone

import pytest

from agent.database.db import Database
from agent.database.repository import Repository
from agent.errors import ErrorCode, OrbitError
from agent.scheduler.service import SchedulerService, compute_next_run
from tests.helpers import StubServer, make_settings


def test_compute_next_run_cron_timezone_and_once():
    base = datetime(2026, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
    r = compute_next_run("0 9 * * *", "America/New_York", base=base)
    assert r["kind"] == "cron" and r["next_run_at"] == "2026-01-15T14:00:00Z"
    r2 = compute_next_run("30 8 * * MON-FRI", "UTC", base=base)
    assert r2["next_run_at"] == "2026-01-16T08:30:00Z"
    once = compute_next_run("2030-01-02T03:04:05Z", "UTC", base=base)
    assert once["kind"] == "once" and once["next_run_at"] == "2030-01-02T03:04:05Z"
    naive = compute_next_run("2030-01-02T03:04:05", "America/New_York", base=base)
    assert naive["next_run_at"] == "2030-01-02T08:04:05Z"
    for bad_expr, tz in [
        ("not a cron", "UTC"),
        ("0 9 * * *", "Mars/Olympus"),
        ("2020-01-01T00:00:00Z", "UTC"),
        ("", "UTC"),
    ]:
        with pytest.raises(OrbitError) as exc:
            compute_next_run(bad_expr, tz, base=base)
        assert exc.value.code == ErrorCode.SCHEDULE_INVALID


def test_schedule_service_truthful_automation_status_and_trigger(tmp_path):
    settings = make_settings(tmp_path)
    db = Database(settings.db_path)
    repo = Repository(db)
    user = repo.create_user("s@example.com", "h", "S")
    project = repo.create_project(user["id"], "Sched Project", "desc")
    scheduler = SchedulerService(settings, repo)
    fired: list[str] = []
    scheduler.set_wake_callback(lambda: fired.append("wake"))

    async def flow():
        sched = await scheduler.create_schedule(
            user_id=user["id"],
            template={"objective": "Prepare the weekly status report", "project_id": project["id"], "execution_mode": "autonomous"},
            expression="0 9 * * *",
            timezone_name="UTC",
            name="Daily status",
        )
        assert sched["automation_status"] == "not_configured"
        assert "SQLite-backed scheduler" in sched["automation_detail"]
        assert sched["next_run_at"].endswith("T09:00:00Z")
        assert sched["enabled"] is True

        # Manual trigger creates a task without advancing a far-future next_run_at.
        res = await scheduler.trigger_internal(sched["id"], triggered_by="sprite_automation")
        assert res["task_id"] and not res["deduplicated"]
        task = repo.get_task(res["task_id"])
        assert task["objective"] == "Prepare the weekly status report"
        assert task["project_id"] == project["id"]
        updated = repo.get_schedule_internal(sched["id"])
        assert updated["next_run_at"] == sched["next_run_at"]
        runs = repo.list_schedule_runs(sched["id"])
        assert len(runs) == 1 and runs[0]["triggered_by"] == "sprite_automation"

        # Second immediate trigger with different actor is deduplicated.
        res2 = await scheduler.trigger_internal(sched["id"], triggered_by="sprite_automation")
        assert res2["deduplicated"] is True
        assert res2["task_id"] == res["task_id"]
        assert len(repo.list_schedule_runs(sched["id"])) == 1

        # A due one-time schedule is claimed, disabled and records a run.
        due_time = (datetime.now(timezone.utc) + timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        once = await scheduler.create_schedule(
            user_id=user["id"],
            template={"objective": "One-time reminder task"},
            expression=due_time,
            timezone_name="UTC",
            name="Once",
        )
        repo.update_schedule(once["id"], {"next_run_at": (datetime.now(timezone.utc) - timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")})
        res3 = await scheduler.trigger_internal(once["id"], triggered_by="sprite_automation")
        assert res3["task_id"]
        after = repo.get_schedule_internal(once["id"])
        assert after["enabled"] is False and after["next_run_at"] is None
        assert after["last_run_at"]
        assert fired

        # SQLite-backed due poller claims a due slot.
        cron_sched = await scheduler.create_schedule(
            user_id=user["id"],
            template={"objective": "Polled follow-up"},
            expression="*/5 * * * *",
            timezone_name="UTC",
        )
        repo.update_schedule(cron_sched["id"], {"next_run_at": (datetime.now(timezone.utc) - timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")})
        results = await scheduler.process_due_schedules()
        assert any(r["schedule_id"] == cron_sched["id"] for r in results)
        # Claiming same due slot again does nothing.
        results2 = await scheduler.process_due_schedules()
        assert not any(r["schedule_id"] == cron_sched["id"] for r in results2)
        after2 = repo.get_schedule_internal(cron_sched["id"])
        assert after2["next_run_at"] > datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    asyncio.run(flow())
    db.close()


def test_sprite_automation_registration_adapter(tmp_path):
    with StubServer() as stub:
        puts: list[dict[str, Any]] = []

        def default_handler(req):
            if req["method"] == "PUT" and "/automations/" in req["path"]:
                puts.append(req)
                if len(puts) == 1:
                    return 200, {"Content-Type": "application/json"}, json.dumps({"data": {"id": "auto_1", "name": "orbit"}})
                return 403, {"Content-Type": "application/json"}, json.dumps({"error": {"message": "permission denied"}})
            if req["method"] == "PATCH":
                return 200, {"Content-Type": "application/json"}, json.dumps({"data": {"enabled": json.loads(req["body"]).get("enabled")}})
            if req["method"] == "DELETE":
                return 204, {}, b""
            return 404, {"Content-Type": "application/json"}, json.dumps({"error": "not found"})

        stub.default_handler = default_handler

        settings = make_settings(
            tmp_path,
            sprites_token="spr-secret-token-value-123",
            sprite_name="my-sprite",
            sprites_api_base=stub.base_url + "/v1",
        )
        db = Database(settings.db_path)
        repo = Repository(db)
        user = repo.create_user("a@example.com", "h", "A")
        scheduler = SchedulerService(settings, repo)

        async def flow():
            sched = await scheduler.create_schedule(
                user_id=user["id"],
                template={"objective": "Check daily report"},
                expression="0 9 * * *",
                timezone_name="America/New_York",
                name="Daily",
            )
            assert sched["automation_status"] == "registered"
            assert sched["automation_name"].startswith("orbit-")
            put_req = puts[0]
            body = json.loads(put_req["body"])
            assert put_req["method"] == "PUT"
            assert put_req["headers"].get("authorization") == "Bearer spr-secret-token-value-123"
            assert put_req["headers"].get("sprites-api-version") == "2026-12-01"
            assert body["when"] == {"type": "cron", "expression": "0 9 * * *", "timezone": "America/New_York"}
            assert body["action"]["type"] == "exec"
            assert body["action"]["argv"][0] == "/bin/sh"
            assert sched["id"] in body["action"]["argv"][2]
            assert "spr-secret-token-value-123" not in json.dumps(sched)

            paused = await scheduler.update_schedule(user["id"], sched["id"], {"enabled": False})
            assert paused["enabled"] is False and paused["automation_status"] == "paused"
            deleted = await scheduler.delete_schedule(user["id"], sched["id"])
            assert deleted is True
            assert stub.requests_for("DELETE", "/v1/sprites/my-sprite/automations/" + sched["automation_name"])

            # Error responses are recorded safely without the token.
            sched2 = await scheduler.create_schedule(
                user_id=user["id"],
                template={"objective": "Second schedule"},
                expression="0 10 * * *",
                timezone_name="UTC",
            )
            assert sched2["automation_status"] == "error"
            assert "spr-secret-token-value-123" not in (sched2["automation_detail"] or "")
            assert "HTTP 403" in (sched2["automation_detail"] or "")
            assert not any("spr-secret-token-value-123" in json.dumps(s) for s in repo.list_schedules(user["id"]))

        asyncio.run(flow())
        db.close()
