#!/usr/bin/env python3
"""Local stub Sprites connector gateway used ONLY by Playwright UI tests.

It lets the browser tests exercise the real connector adapter + approval
workflow over HTTP without a Fly.io account. It is explicitly a test double
and is never referenced by the Orbit runtime in production mode.
"""
from __future__ import annotations

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

LOG: list[dict] = []
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    public_url = "http://127.0.0.1:8099"

    def log_message(self, fmt, *args):  # noqa: A003
        pass

    def _send(self, status: int, payload, headers: dict | None = None) -> None:
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _handle(self, method: str) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        path = urlsplit(self.path).path
        parsed: object = None
        if raw and "json" in (self.headers.get("Content-Type") or ""):
            try:
                parsed = json.loads(raw)
            except ValueError:
                parsed = None

        if path == "/__log" and method == "GET":
            with LOCK:
                self._send(200, {"requests": list(LOG)})
            return
        if path == "/__reset" and method == "POST":
            with LOCK:
                LOG.clear()
            self._send(200, {"ok": True})
            return
        if path == "/gateway/list" and method == "GET":
            base = self.public_url.rstrip("/")
            self._send(
                200,
                {
                    "connections": [
                        {
                            "id": "conn_gh",
                            "provider": "github",
                            "name": "github",
                            "gateway_base_url": base + "/gateway/github/conn_gh",
                            "usage_snippet": "GET <gateway>/repos/{owner}/{repo}/issues",
                            "scopes": ["public_repo"],
                        },
                        {
                            "id": "conn_box",
                            "provider": "box",
                            "name": "box",
                            "gateway_base_url": base + "/gateway/box/conn_box",
                            "usage_snippet": "GET <gateway>/2.0/folders/0/items",
                            "scopes": ["read_write"],
                        },
                    ],
                    "restricted": [],
                    "available": [{"provider": "openrouter", "name": "openrouter", "setup_url": "https://fly.io/app/connectors"}],
                },
            )
            return

        if path == "/gateway/github/conn_gh/rate_limit" and method == "GET":
            self._send(200, {"resources": {"core": {"limit": 5000, "remaining": 4999}}, "rate": {"limit": 5000, "remaining": 4999}})
            return
        if path == "/gateway/github/conn_gh/repos/acme/robot" and method == "GET":
            self._send(200, {
                "full_name": "acme/robot",
                "description": "Robot firmware and fleet control",
                "html_url": "https://github.com/acme/robot",
                "default_branch": "main",
                "language": "Python",
                "stargazers_count": 42,
                "open_issues_count": 2,
                "pushed_at": "2026-12-20T10:00:00Z",
            })
            return
        if path == "/gateway/github/conn_gh/repos/acme/robot/issues":
            if method == "GET":
                self._send(200, [
                    {"number": 12, "title": "Improve sensor calibration", "state": "open", "html_url": "https://github.com/acme/robot/issues/12", "updated_at": "2026-12-19T10:00:00Z", "user": {"login": "alice"}},
                    {"number": 11, "title": "Upgrade firmware CI", "state": "open", "html_url": "https://github.com/acme/robot/pull/11", "pull_request": {"url": "x"}, "updated_at": "2026-12-18T10:00:00Z", "user": {"login": "bob"}},
                ])
                return
            if method == "POST":
                body = parsed if isinstance(parsed, dict) else {}
                with LOCK:
                    LOG.append({"method": "POST", "path": path, "body": body, "title": body.get("title")})
                self._send(201, {
                    "number": 17,
                    "html_url": "https://github.com/acme/robot/issues/17",
                    "title": body.get("title", "Issue"),
                    "state": "open",
                })
                return

        if path == "/gateway/box/conn_box/2.0/folders/0/items" and method == "GET":
            self._send(200, {"entries": [{"id": "f1", "name": "Reports", "type": "folder"}], "total_count": 1})
            return
        if path == "/gateway/box/conn_box/2.0/files/content" and method == "POST":
            with LOCK:
                LOG.append({"method": "POST", "path": path, "size": len(raw)})
            self._send(201, {"entries": [{"id": "boxfile_123", "name": "report.md", "type": "file"}]})
            return

        self._send(404, {"error": {"message": f"stub route not found: {method} {path}"}})

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")

    def do_PATCH(self):
        self._handle("PATCH")

    def do_DELETE(self):
        self._handle("DELETE")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8099)
    parser.add_argument("--public-url", default=None)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    Handler.public_url = args.public_url or f"http://127.0.0.1:{args.port}"
    server.daemon_threads = True
    print(f"Gateway stub ready on {Handler.public_url}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
