from __future__ import annotations

import json

from tests.helpers import create_memory, create_project, make_settings, register_user, run_app, start_task, wait_task


def test_auth_cookie_csrf_logout_and_error_shapes(tmp_path):
    settings = make_settings(tmp_path)
    with run_app(settings) as (client, app):
        # Public health
        h = client.get("/api/health")
        assert h.status_code == 200 and h.json()["status"] == "ok"
        # Unauthenticated access denied
        r = client.get("/api/tasks")
        assert r.status_code == 401 and r.json()["code"] == "UNAUTHORIZED"

        r = client.post(
            "/api/auth/register",
            json={"email": "Auth@Example.com", "password": "password123", "display_name": "Auth User"},
        )
        assert r.status_code == 201
        data = r.json()
        assert data["user"]["email"] == "auth@example.com"
        assert "password_hash" not in data["user"]
        csrf = data["csrf_token"]
        set_cookies = r.headers.get_list("set-cookie")
        session_cookie = next(c for c in set_cookies if c.startswith("orbit_session="))
        csrf_cookie = next(c for c in set_cookies if c.startswith("orbit_csrf="))
        assert "HttpOnly" in session_cookie and "SameSite=lax" in session_cookie.replace("samesite", "SameSite")
        assert "HttpOnly" not in csrf_cookie

        # Duplicate email
        r = client.post("/api/auth/register", json={"email": "auth@example.com", "password": "password123"})
        assert r.status_code == 409 and r.json()["code"] == "CONFLICT"

        # CSRF required for mutations
        r = client.post("/api/projects", json={"name": "No CSRF"})
        assert r.status_code == 403 and r.json()["code"] == "CSRF_FAILED"
        r = client.post("/api/projects", json={"name": "Bad CSRF"}, headers={"X-CSRF-Token": "wrong"})
        assert r.status_code == 403 and r.json()["code"] == "CSRF_FAILED"
        r = client.post("/api/projects", json={"name": "Good"}, headers={"X-CSRF-Token": csrf})
        assert r.status_code == 201

        # Validation error shape
        r = client.post("/api/tasks", json={"objective": "x"}, headers={"X-CSRF-Token": csrf})
        assert r.status_code == 422
        body = r.json()
        assert body["code"] == "VALIDATION_ERROR" and isinstance(body["details"], list)
        assert "traceback" not in json.dumps(body).lower()

        # Wrong password generic 401
        client.cookies.clear()
        r = client.post("/api/auth/login", json={"email": "auth@example.com", "password": "wrong-password"})
        assert r.status_code == 401 and r.json()["code"] == "UNAUTHORIZED"
        r = client.post("/api/auth/login", json={"email": "auth@example.com", "password": "password123"})
        assert r.status_code == 200
        csrf = r.json()["csrf_token"]
        me = client.get("/api/auth/me")
        assert me.status_code == 200 and me.json()["user"]["email"] == "auth@example.com"
        assert me.json()["csrf_token"] == csrf

        # Logout requires CSRF; then session invalid.
        assert client.post("/api/auth/logout").status_code == 403
        assert client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 200
        assert client.get("/api/tasks").status_code == 401

        # Unknown API route returns standardized 404, not HTML traceback.
        r = client.get("/api/does-not-exist")
        assert r.status_code == 404 and r.json()["code"] == "NOT_FOUND"


def test_ownership_isolation_and_no_internal_leakage(tmp_path):
    settings = make_settings(tmp_path)
    with run_app(settings) as (client, app):
        alice = register_user(client, email="alice@example.com")
        project = create_project(client, alice, "Alice Project")
        memory = create_memory(client, alice, "Alice prefers concise robotics reports.", project["id"])
        task = start_task(
            client,
            alice,
            "Prepare a project status brief for Alice Project and deliver a Markdown report",
            project["id"],
        )
        done = wait_task(client, task["id"], timeout=15)
        assert done["status"] == "completed", done.get("error_message")
        artifact_id = done["artifacts"][0]["id"]

        # Switch to Bob in the same client session.
        bob = register_user(client, email="bob@example.com")
        for method, path in [
            ("GET", f"/api/projects/{project['id']}"),
            ("GET", f"/api/memory/{memory['id']}"),
            ("GET", f"/api/tasks/{task['id']}"),
            ("GET", f"/api/tasks/{task['id']}/events/history"),
            ("GET", f"/api/artifacts/{artifact_id}"),
            ("GET", f"/api/artifacts/{artifact_id}/download"),
            ("GET", f"/api/tasks?project_id={project['id']}"),
            ("POST", f"/api/tasks/{task['id']}/cancel"),
            ("POST", f"/api/tasks/{task['id']}/approve"),
            ("POST", f"/api/tasks/{task['id']}/reject"),
        ]:
            resp = client.request(method, path, headers=bob["headers"] if method == "POST" else None, json={} if method == "POST" else None)
            assert resp.status_code in (404,), f"{method} {path} -> {resp.status_code} {resp.text}"
        assert client.delete(f"/api/memory/{memory['id']}", headers=bob["headers"]).status_code == 404
        assert client.delete(f"/api/projects/{project['id']}", headers=bob["headers"]).status_code == 404
        # Bob's lists are empty (no cross-user data).
        assert client.get("/api/tasks").json()["total"] == 0
        assert client.get("/api/memory").json()["count"] == 0
        assert client.get("/api/artifacts").json()["count"] == 0
        assert client.get("/api/projects").json()["count"] == 0

        # Agent status must not leak secrets or filesystem paths.
        st = client.get("/api/agent/status")
        assert st.status_code == 200
        text = json.dumps(st.json())
        assert str(tmp_path) not in text
        assert settings.internal_token not in text
        assert settings.session_secret not in text
        assert "data_dir" not in text and "database_path" not in text
        assert "connector_gateway" in st.json() and "scheduler" in st.json()


def test_register_rejects_password_over_72_utf8_bytes_and_accepts_72_byte_boundary(tmp_path):
    settings = make_settings(tmp_path)
    with run_app(settings) as (client, app):
        # 72 characters but 144 UTF-8 bytes — bcrypt's 72-byte limit must not become a 500.
        r = client.post(
            "/api/auth/register",
            json={"email": "multibyte@example.com", "password": "é" * 72},
        )
        assert r.status_code == 422, r.text
        body = r.json()
        assert body["code"] == "VALIDATION_ERROR"
        assert "72" in json.dumps(body) and "traceback" not in json.dumps(body).lower()

        # Exactly 72 bytes works (ASCII and multibyte).
        r = client.post(
            "/api/auth/register",
            json={"email": "ascii72@example.com", "password": "a" * 72},
        )
        assert r.status_code == 201, r.text
        r = client.post(
            "/api/auth/register",
            json={"email": "mb36@example.com", "password": "é" * 36},
        )
        assert r.status_code == 201, r.text


def test_project_name_validation_rejects_blank_and_trims_whitespace(tmp_path):
    settings = make_settings(tmp_path)
    with run_app(settings) as (client, app):
        auth = register_user(client, email="project-validation@example.com")
        for blank in (" ", "   ", "", "\t\n"):
            r = client.post("/api/projects", json={"name": blank}, headers=auth["headers"])
            assert r.status_code == 422, (repr(blank), r.status_code, r.text)

        r = client.post(
            "/api/projects",
            json={"name": "  QA Alpha  ", "description": "  status  "},
            headers=auth["headers"],
        )
        assert r.status_code == 201, r.text
        project = r.json()["project"]
        assert project["name"] == "QA Alpha"
        assert project["description"] == "status"

        for invalid in ({"name": " "}, {"name": ""}, {"name": None}):
            r = client.patch(
                f"/api/projects/{project['id']}",
                json=invalid,
                headers=auth["headers"],
            )
            assert r.status_code == 422, (invalid, r.status_code, r.text)

        r = client.patch(
            f"/api/projects/{project['id']}",
            json={"name": "  QA Beta  "},
            headers=auth["headers"],
        )
        assert r.status_code == 200, r.text
        assert r.json()["project"]["name"] == "QA Beta"
