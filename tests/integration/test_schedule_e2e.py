from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from tests.helpers import (
    create_project,
    make_settings,
    register_user,
    run_app,
    start_task,
    wait_task,
)


def test_schedule_crud_validation_and_local_scheduler_fires_once(tmp_path):
    settings = make_settings(tmp_path, scheduler_poll_seconds=0.2)
    with run_app(settings) as (client, app):
        auth = register_user(client, email="schedule@example.com")
        project = create_project(client, auth, "Scheduled Project", "Project for scheduled work")

        # Invalid schedules are rejected with controlled errors.
        for payload in [
            {"objective": "Do something", "schedule_expression": "not a schedule", "timezone": "UTC"},
            {"objective": "Do something", "schedule_expression": "0 9 * * *", "timezone": "Mars/Phobos"},
            {"objective": "Do something", "schedule_expression": "2020-01-01T00:00:00Z", "timezone": "UTC"},
        ]:
            r = client.post("/api/schedules", json=payload, headers=auth["headers"])
            assert r.status_code == 422 and r.json()["code"] == "SCHEDULE_INVALID"

        # Scheduled task due in ~2 seconds; local DB-backed scheduler fires it once.
        due = (datetime.now(timezone.utc) + timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        r = client.post(
            "/api/schedules",
            json={
                "name": "Once reminder",
                "schedule_expression": due,
                "timezone": "UTC",
                "task_template": {
                    "objective": "Prepare a project status brief for Scheduled Project and deliver a Markdown report",
                    "project_id": project["id"],
                    "execution_mode": "autonomous",
                },
            },
            headers=auth["headers"],
        )
        assert r.status_code == 201, r.text
        schedule = r.json()["schedule"]
        assert schedule["kind"] == "once" and schedule["enabled"] is True
        assert schedule["next_run_at"] == due
        assert schedule["automation_status"] == "not_configured"
        assert "SQLite-backed scheduler" in schedule["automation_detail"]
        sid = schedule["id"]

        listed = client.get("/api/schedules").json()
        assert listed["count"] == 1 and listed["schedules"][0]["id"] == sid

        # Wait for the schedule to fire and become disabled.
        deadline = time.time() + 12
        fired_schedule = None
        while time.time() < deadline:
            s = client.get(f"/api/schedules/{sid}").json()["schedule"]
            if s["last_run_at"] and s["enabled"] is False and s.get("last_task_id"):
                fired_schedule = s
                break
            time.sleep(0.15)
        assert fired_schedule, "schedule did not fire"
        assert fired_schedule["next_run_at"] is None
        task_id = fired_schedule["last_task_id"]
        done = wait_task(client, task_id, timeout=15)
        assert done["status"] == "completed", done.get("error_message")
        assert done["objective"].startswith("Prepare a project status brief for Scheduled Project")
        assert done["project_id"] == project["id"]
        assert done["artifacts"] and done["artifacts"][0]["size_bytes"] > 0
        assert fired_schedule["runs"] and fired_schedule["runs"][0]["triggered_by"] == "local_scheduler"
        assert fired_schedule["runs"][0]["task_id"] == task_id
        events = client.get(f"/api/tasks/{task_id}/events/history").json()["events"]
        created_ev = events[0]
        assert created_ev["event_type"] == "task.created"
        assert created_ev["payload"]["schedule_id"] == sid

        # Disabled one-time schedule does not fire again.
        time.sleep(1.0)
        s2 = client.get(f"/api/schedules/{sid}").json()["schedule"]
        assert s2["enabled"] is False and s2["last_task_id"] == task_id
        assert len(s2["runs"]) == 1

        # PATCH: create a cron schedule, pause it, update it, then delete.
        r = client.post(
            "/api/schedules",
            json={
                "name": "Daily report",
                "objective": "Prepare a project status brief for Scheduled Project and deliver a Markdown report",
                "project_id": project["id"],
                "schedule_expression": "0 9 * * *",
                "timezone": "UTC",
            },
            headers=auth["headers"],
        )
        assert r.status_code == 201
        cron_s = r.json()["schedule"]
        assert cron_s["kind"] == "cron" and cron_s["next_run_at"].endswith("09:00:00Z")
        r = client.patch(f"/api/schedules/{cron_s['id']}", json={"enabled": False}, headers=auth["headers"])
        assert r.status_code == 200 and r.json()["schedule"]["enabled"] is False
        r = client.patch(
            f"/api/schedules/{cron_s['id']}",
            json={"enabled": True, "schedule_expression": "30 10 * * 1-5", "name": "Weekday report"},
            headers=auth["headers"],
        )
        assert r.status_code == 200
        updated = r.json()["schedule"]
        assert updated["enabled"] is True and updated["name"] == "Weekday report"
        assert updated["schedule_expression"] == "30 10 * * 1-5"
        assert updated["next_run_at"].endswith("Z")
        # Run now creates a task without moving the schedule's next_run_at; other users cannot trigger it.
        before_next = updated["next_run_at"]
        r = client.post(f"/api/schedules/{cron_s['id']}/run", headers=auth["headers"])
        assert r.status_code == 201, r.text
        run_body = r.json()
        assert run_body["task_id"] and run_body["next_run_at"] == before_next
        run_task = wait_task(client, run_body["task_id"], timeout=15)
        assert run_task["status"] == "completed"
        run_detail = client.get(f"/api/schedules/{cron_s['id']}").json()["schedule"]
        assert run_detail["next_run_at"] == before_next
        assert any(run["triggered_by"] == "manual" for run in run_detail["runs"])
        other = register_user(client, email="schedule-other@example.com")
        assert client.post(f"/api/schedules/{cron_s['id']}/run", headers=other["headers"]).status_code == 404
        # Sign back in as the schedule owner for the remaining PATCH/DELETE checks.
        relogin = client.post(
            "/api/auth/login",
            json={"email": auth["email"], "password": auth["password"]},
        )
        assert relogin.status_code == 200
        auth["headers"] = {"X-CSRF-Token": relogin.json()["csrf_token"]}

        assert client.patch(f"/api/schedules/{cron_s['id']}", json={}, headers=auth["headers"]).status_code == 422
        assert client.delete(f"/api/schedules/{cron_s['id']}", headers=auth["headers"]).status_code == 204
        assert client.get(f"/api/schedules/{cron_s['id']}").status_code == 404


def test_internal_sprite_automation_trigger_authentication_and_dedupe(tmp_path):
    settings = make_settings(tmp_path)
    with run_app(settings) as (client, app):
        auth = register_user(client, email="internal@example.com")
        project = create_project(client, auth, "Internal Project")
        r = client.post(
            "/api/schedules",
            json={
                "name": "Sprite automation target",
                "objective": "Prepare a project status brief for Internal Project and deliver a Markdown report",
                "project_id": project["id"],
                "schedule_expression": "0 9 * * *",
                "timezone": "UTC",
            },
            headers=auth["headers"],
        )
        assert r.status_code == 201
        sid = r.json()["schedule"]["id"]
        before = r.json()["schedule"]["next_run_at"]

        # Unauthenticated internal trigger is rejected.
        r = client.post(f"/api/internal/schedules/{sid}/trigger")
        assert r.status_code == 401
        r = client.post(f"/api/internal/schedules/{sid}/trigger", headers={"X-Orbit-Internal": "wrong-token"})
        assert r.status_code == 401

        # Correct internal token triggers a manual run without moving next_run_at.
        r = client.post(
            f"/api/internal/schedules/{sid}/trigger",
            headers={"X-Orbit-Internal": settings.internal_token},
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["task_id"] and body["deduplicated"] is False and body["skipped"] is False
        assert body["next_run_at"] == before
        task = wait_task(client, body["task_id"], timeout=15)
        assert task["status"] == "completed"
        assert task["objective"].startswith("Prepare a project status brief for Internal Project")

        # Immediate repeat is deduplicated.
        r2 = client.post(
            f"/api/internal/schedules/{sid}/trigger",
            headers={"X-Orbit-Internal": settings.internal_token},
        )
        assert r2.status_code == 200
        assert r2.json()["deduplicated"] is True and r2.json()["task_id"] == body["task_id"]

        # Paused schedule: no run until it is due / explicitly triggered; internal trigger skips?
        r = client.patch(f"/api/schedules/{sid}", json={"enabled": False}, headers=auth["headers"])
        assert r.json()["schedule"]["enabled"] is False
        # Create a fresh paused schedule (no recent run) to verify the disabled skip path.
        r = client.post(
            "/api/schedules",
            json={
                "objective": "Prepare a project status brief for Internal Project and deliver a Markdown report",
                "schedule_expression": "0 10 * * *",
            },
            headers=auth["headers"],
        )
        sid2 = r.json()["schedule"]["id"]
        client.patch(f"/api/schedules/{sid2}", json={"enabled": False}, headers=auth["headers"])
        r3 = client.post(
            f"/api/internal/schedules/{sid2}/trigger",
            headers={"X-Orbit-Internal": settings.internal_token},
        )
        assert r3.status_code == 200
        assert r3.json()["skipped"] is True and r3.json()["task_id"] is None
