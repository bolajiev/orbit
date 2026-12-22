"""Shared test helpers and a lightweight configurable HTTP stub server."""
from __future__ import annotations

import json
import threading
import time
import uuid
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient

from agent.config import Settings
from agent.main import create_app


def make_settings(tmp_path: Path, **overrides: Any) -> Settings:
    defaults: dict[str, Any] = {
        "data_dir": tmp_path / "data",
        "app_env": "test",
        "session_secret": "test-session-secret-" + "x" * 32,
        "internal_token": "test-internal-token",
        "planner_mode": "heuristic",
        "cookie_secure": False,
        "research_timeout_seconds": 5,
        "research_max_sources": 5,
        "scheduler_poll_seconds": 0.15,
        "enable_local_scheduler": True,
        "sprites_token": "",
        "sprite_name": "",
        "model_base_url": "",
        "model_name": "",
        "model_api_key": "",
    }
    defaults.update(overrides)
    return Settings(**defaults)


@contextmanager
def run_app(settings: Settings):
    app = create_app(settings)
    with TestClient(app) as client:
        yield client, app


def register_user(client: TestClient, email: str | None = None, password: str = "password123", display_name: str = "Test User") -> dict[str, Any]:
    email = email or f"user-{uuid.uuid4().hex[:8]}@example.com"
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "display_name": display_name},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {
        "email": email,
        "password": password,
        "headers": {"X-CSRF-Token": data["csrf_token"]},
        "user": data["user"],
        "csrf": data["csrf_token"],
    }


def create_project(client: TestClient, auth: dict[str, Any], name: str = "Test Project", description: str = "Project context") -> dict[str, Any]:
    resp = client.post(
        "/api/projects",
        json={"name": name, "description": description},
        headers=auth["headers"],
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["project"]


def create_memory(client: TestClient, auth: dict[str, Any], content: str, project_id: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"content": content}
    if project_id:
        payload["project_id"] = project_id
    resp = client.post("/api/memory", json=payload, headers=auth["headers"])
    assert resp.status_code == 201, resp.text
    return resp.json()["memory"]


def start_task(client: TestClient, auth: dict[str, Any], objective: str, project_id: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"objective": objective}
    if project_id:
        payload["project_id"] = project_id
    resp = client.post("/api/tasks", json=payload, headers=auth["headers"])
    assert resp.status_code == 201, resp.text
    return resp.json()


def wait_task(
    client: TestClient,
    task_id: str,
    *,
    timeout: float = 15.0,
    until: Callable[[dict[str, Any]], bool] | None = None,
) -> dict[str, Any]:
    deadline = time.time() + timeout
    last: dict[str, Any] = {}
    while time.time() < deadline:
        resp = client.get(f"/api/tasks/{task_id}")
        assert resp.status_code == 200, resp.text
        last = resp.json()
        if until is not None:
            if until(last):
                return last
        elif last["status"] in ("completed", "failed", "cancelled"):
            return last
        time.sleep(0.1)
    raise AssertionError(f"Task {task_id} did not reach expected state in {timeout}s: {json.dumps(last)[:800]}")


class StubServer:
    """Threaded local HTTP stub for connector gateway, model, and research tests."""

    def __init__(self) -> None:
        self.routes: dict[tuple[str, str], Callable[..., Any]] = {}
        self.default_handler: Callable[..., Any] | None = None
        self.requests: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def route(self, method: str, path: str, handler: Callable[..., Any] | Any, status: int = 200) -> None:
        if callable(handler) and not isinstance(handler, (dict, list, tuple)):
            fn = handler
        else:
            payload = handler
            def fn(req: dict[str, Any], _payload=payload, _status=status):
                return _status, {"Content-Type": "application/json"}, json.dumps(_payload).encode()
        self.routes[(method.upper(), path)] = fn

    def start(self) -> "StubServer":
        parent = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
                pass

            def _handle(self, method: str) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                split = urlsplit(self.path)
                req = {
                    "method": method,
                    "path": split.path,
                    "raw_path": self.path,
                    "query": {k: v[0] if len(v) == 1 else v for k, v in parse_qs(split.query).items()},
                    "headers": {k.lower(): v for k, v in self.headers.items()},
                    "body": body,
                }
                with parent._lock:
                    parent.requests.append(req)
                    handler = parent.routes.get((method, split.path))
                if handler is None and parent.default_handler is not None:
                    handler = parent.default_handler
                if handler is None:
                    status, headers, payload = 404, {"Content-Type": "application/json"}, json.dumps({"error": "stub route not found", "path": split.path}).encode()
                else:
                    result = handler(req)
                    if isinstance(result, tuple):
                        status, headers, payload = result[0], result[1], result[2]
                    else:
                        status, headers, payload = 200, {"Content-Type": "application/json"}, json.dumps(result).encode()
                if isinstance(payload, str):
                    payload = payload.encode()
                try:
                    self.send_response(status)
                    for k, v in (headers or {}).items():
                        self.send_header(k, v)
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def do_GET(self) -> None:
                self._handle("GET")

            def do_POST(self) -> None:
                self._handle("POST")

            def do_PUT(self) -> None:
                self._handle("PUT")

            def do_PATCH(self) -> None:
                self._handle("PATCH")

            def do_DELETE(self) -> None:
                self._handle("DELETE")

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    @property
    def base_url(self) -> str:
        assert self._server is not None
        host, port = self._server.server_address
        return f"http://{host}:{port}"

    def stop(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()
        if self._thread:
            self._thread.join(timeout=2)

    def requests_for(self, method: str, path: str) -> list[dict[str, Any]]:
        with self._lock:
            return [r for r in self.requests if r["method"] == method and r["path"] == path]

    def __enter__(self) -> "StubServer":
        return self.start()

    def __exit__(self, *exc: Any) -> None:
        self.stop()
