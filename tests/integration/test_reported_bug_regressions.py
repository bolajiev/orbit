from __future__ import annotations

from tests.helpers import (
    make_settings,
    register_user,
    run_app,
    start_task,
    wait_task,
)


def test_reminder_and_memory_goals_persist_narrow_plans_with_client_timezone(tmp_path):
    settings = make_settings(tmp_path)
    with run_app(settings) as (client, app):
        auth = register_user(client, email="narrow-goals@example.com")

        # Reminder: no Wikipedia/report steps, schedule uses supplied local timezone.
        r = client.post(
            "/api/tasks",
            json={
                "objective": "Remind me to review the research report tomorrow at 9am.",
                "timezone": "America/Los_Angeles",
            },
            headers=auth["headers"],
        )
        assert r.status_code == 201, r.text
        reminder_task = r.json()
        assert reminder_task["timezone"] == "America/Los_Angeles"
        done = wait_task(client, reminder_task["id"], timeout=20)
        assert done["status"] == "completed", done.get("error_message")
        assert [s["tool_name"] for s in done["steps"]] == ["memory.search", "schedule.create"]
        assert done["artifacts"] == []
        schedule_step = done["steps"][1]
        assert schedule_step["arguments"]["timezone"] == "America/Los_Angeles"
        assert schedule_step["arguments"]["schedule_expression"].endswith("T17:00:00Z")
        assert schedule_step["result"]["timezone"] == "America/Los_Angeles"
        schedules = client.get("/api/schedules").json()["schedules"]
        assert len(schedules) == 1
        assert schedules[0]["timezone"] == "America/Los_Angeles"
        assert schedules[0]["next_run_at"].endswith("T17:00:00Z")

        # Memory-only: no research/report artifact, saved durable memory only.
        memory_objective = (
            "Remember that I prefer all reports in concise bullet points and always label unverified pricing."
        )
        task = start_task(client, auth, memory_objective)
        done_mem = wait_task(client, task["id"], timeout=20)
        assert done_mem["status"] == "completed", done_mem.get("error_message")
        assert [s["tool_name"] for s in done_mem["steps"]] == ["memory.search", "memory.save"]
        assert done_mem["artifacts"] == []
        assert done_mem["plan"]["deliverable"]["type"] == "memory_entry"
        assert done_mem["plan"]["deliverable"]["title"] == "Memory Note"
        memories = client.get("/api/memory").json()["memories"]
        assert any("concise bullet points" in m["content"] for m in memories)
        assert not any(
            "Research" in (a.get("title") or "") for a in client.get("/api/artifacts").json()["artifacts"]
        )

        # Invalid timezone rejected cleanly.
        bad = client.post(
            "/api/tasks",
            json={"objective": "Remind me tomorrow at 9am", "timezone": "Mars/Phobos"},
            headers=auth["headers"],
        )
        assert bad.status_code == 422
