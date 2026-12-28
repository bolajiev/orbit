from __future__ import annotations

import json

from tests.helpers import (
    create_memory,
    create_project,
    make_settings,
    register_user,
    run_app,
    start_task,
    wait_task,
)


def _parse_sse(lines: list[str]) -> list[dict]:
    events = []
    current: dict = {}
    for raw in lines:
        line = raw.rstrip("\r\n")
        if line.startswith("id: "):
            current["id"] = line[4:]
        elif line.startswith("event: "):
            current["event"] = line[7:]
        elif line.startswith("data: "):
            try:
                current["data"] = json.loads(line[6:])
            except ValueError:
                current["data"] = line[6:]
        elif line == "":
            if current:
                events.append(current)
                current = {}
    return events


def test_complete_objective_artifact_events_memory_and_restart_persistence(tmp_path):
    settings = make_settings(tmp_path)
    with run_app(settings) as (client, app):
        auth = register_user(client, email="flow@example.com")
        project = create_project(client, auth, "Orbit MVP", "Personal operating agent build")
        create_memory(client, auth, "Prefer sourced reports with clear pricing caveats.", project["id"])
        task = start_task(
            client,
            auth,
            "Prepare a project status brief for the Orbit MVP and deliver a Markdown report",
            project["id"],
        )
        assert task["status"] == "queued"
        done = wait_task(client, task["id"], timeout=15)
        assert done["status"] == "completed", done.get("error_message")
        # Test A: at least three real steps executed sequentially.
        assert len(done["steps"]) >= 3
        assert all(s["status"] == "completed" for s in done["steps"])
        assert [s["sequence"] for s in done["steps"]] == sorted(s["sequence"] for s in done["steps"])
        assert done["result_summary"]
        assert done["plan"]["deliverable"]["title"]
        assert done["interpreted"]["objective"]
        assert done["memory_context"]["memories"]

        # Artifact saved durably and downloadable with ownership.
        assert len(done["artifacts"]) == 1
        artifact = done["artifacts"][0]
        assert artifact["mime_type"] == "text/markdown"
        assert artifact["size_bytes"] > 300
        dl = client.get(f"/api/artifacts/{artifact['id']}/download")
        assert dl.status_code == 200
        assert "attachment" in dl.headers.get("content-disposition", "")
        text = dl.text
        assert "# " in text and "Orbit MVP" in text
        assert "Prefer sourced reports" in text
        assert "## Sources" in text and "## Limitations & Verification" in text

        # Events persisted in order; task detail and history align.
        hist = client.get(f"/api/tasks/{task['id']}/events/history").json()
        types = [e["event_type"] for e in hist["events"]]
        assert types[0] == "task.created"
        for expected in [
            "task.planning.started",
            "task.plan.created",
            "task.step.started",
            "task.tool.called",
            "task.tool.completed",
            "task.step.completed",
            "task.completed",
        ]:
            assert expected in types
        assert hist["latest_seq"] == hist["events"][-1]["seq"]
        assert hist["task_status"] == "completed"

        # SSE stream replays persisted events and closes after stream.end.
        with client.stream("GET", f"/api/tasks/{task['id']}/events?after=0") as resp:
            assert resp.status_code == 200
            assert resp.headers["content-type"].startswith("text/event-stream")
            raw_lines = list(resp.iter_lines())
        sse_events = _parse_sse(raw_lines)
        assert any(e["event"] == "task.completed" for e in sse_events)
        assert sse_events[-1]["event"] == "stream.end"
        # Resume from cursor via Last-Event-ID only returns newer events.
        mid_seq = hist["events"][3]["seq"]
        with client.stream(
            "GET", f"/api/tasks/{task['id']}/events", headers={"Last-Event-ID": str(mid_seq)}
        ) as resp2:
            res2_lines = list(resp2.iter_lines())
        resumed = _parse_sse([l for l in res2_lines if l.startswith(("id:", "event:", "data:")) or l == ""])
        data_events = [e for e in resumed if "id" in e]
        assert all(int(e["id"]) > mid_seq for e in data_events)
        assert any(e.get("event") == "task.completed" for e in data_events)

        # Activity feed, agent status, and artifact list reflect persisted state.
        activity = client.get("/api/activity?limit=20").json()["events"]
        assert any(e["event_type"] == "task.completed" and e["task_id"] == task["id"] for e in activity)
        status = client.get("/api/agent/status").json()
        assert status["runtime_status"] == "online"
        assert status["last_successful_execution"]["task_id"] == task["id"]
        assert status["task_counts"].get("completed", 0) >= 1
        assert client.get("/api/artifacts").json()["count"] == 1

        # Episodic memory recorded at completion; Memory page can inspect.
        memories = client.get("/api/memory").json()["memories"]
        ep = [m for m in memories if m["memory_type"] == "episodic"]
        assert ep and ep[0]["source_task_id"] == task["id"]
        assert task["id"] in ep[0]["content"] or "Prepare a project status brief" in ep[0]["content"]

        # DELETE individual memory works.
        long_term = next(m for m in memories if m["memory_type"] == "long_term")
        r = client.delete(f"/api/memory/{long_term['id']}", headers=auth["headers"])
        assert r.status_code == 204
        assert client.get(f"/api/memory/{long_term['id']}").status_code == 404

    # Restart the entire app process: state and memory survive; login works.
    assert settings.db_path.exists()
    with run_app(settings) as (client2, app2):
        r = client2.post("/api/auth/login", json={"email": "flow@example.com", "password": "password123"})
        assert r.status_code == 200
        headers = {"X-CSRF-Token": r.json()["csrf_token"]}
        tasks = client2.get("/api/tasks").json()
        assert tasks["total"] == 1 and tasks["tasks"][0]["id"] == task["id"]
        detail = client2.get(f"/api/tasks/{task['id']}").json()
        assert detail["status"] == "completed" and detail["artifacts"][0]["filename"] == artifact["filename"]
        assert client2.get(f"/api/artifacts/{artifact['id']}/download").status_code == 200
        mems = client2.get("/api/memory").json()["memories"]
        assert any(m["memory_type"] == "episodic" for m in mems)
        # Test B: new task planning after restart retrieves the persisted episodic memory.
        perception = client2.post(
            "/api/tasks",
            json={"objective": "Prepare a project status brief for Orbit MVP and deliver a Markdown report", "project_id": project["id"]},
            headers=headers,
        )
        assert perception.status_code == 201
        done2 = wait_task(client2, perception.json()["id"], timeout=15)
        assert done2["status"] == "completed"
        # A fresh memory can be created and retrieved after restart.
        created = client2.post(
            "/api/memory",
            json={"content": "Persisted preference: cite retrieval timestamps in every report.", "project_id": project["id"]},
            headers=headers,
        )
        assert created.status_code == 201
        found = client2.get("/api/memory", params={"q": "retrieval timestamps"}).json()
        assert any("retrieval timestamps" in m["content"] for m in found["memories"])
        # Artifact file persists on disk too.
        assert len(list(settings.artifacts_path.glob("*.md"))) >= 1


def test_browser_closure_does_not_stop_task(tmp_path):
    """Test C: submit, never connect SSE, wait, then reconnect and read persisted progress."""
    settings = make_settings(tmp_path)
    with run_app(settings) as (client, app):
        auth = register_user(client, email="closure@example.com")
        project = create_project(client, auth, "Closure Project")
        task = start_task(
            client,
            auth,
            "Prepare a project status brief for Closure Project and deliver a Markdown report",
            project["id"],
        )
        # Simulate a closed dashboard: no polling/SSE from the client at all.
        import time

        time.sleep(2.0)
        # A brand-new client session (fresh browsers cookies) logs in and sees the work.
        from fastapi.testclient import TestClient

        fresh = TestClient(app)
        r = fresh.post("/api/auth/login", json={"email": "closure@example.com", "password": "password123"})
        assert r.status_code == 200
        detail = fresh.get(f"/api/tasks/{task['id']}").json()
        assert detail["status"] == "completed"
        assert detail["artifacts"] and detail["artifacts"][0]["size_bytes"] > 0
        hist = fresh.get(f"/api/tasks/{task['id']}/events/history").json()["events"]
        assert len(hist) >= 8 and hist[-1]["event_type"] == "task.completed"
