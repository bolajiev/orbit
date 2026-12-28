#!/usr/bin/env python3
"""Seed a demo Orbit account through the public API (no direct DB writes).

Usage:
    .venv/bin/python scripts/seed_demo.py --api http://127.0.0.1:8010

Credentials default to demo@orbit.local / orbit-demo-2026 and can be
overridden with ORBIT_DEMO_EMAIL / ORBIT_DEMO_PASSWORD.
"""
from __future__ import annotations

import argparse
import os
import sys
import time

import httpx


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default=os.environ.get("ORBIT_API_URL", "http://127.0.0.1:8010"))
    parser.add_argument("--email", default=os.environ.get("ORBIT_DEMO_EMAIL", "demo@orbit.local"))
    parser.add_argument("--password", default=os.environ.get("ORBIT_DEMO_PASSWORD", "orbit-demo-2026"))
    args = parser.parse_args()

    base = args.api.rstrip("/")
    client = httpx.Client(base_url=base, timeout=30.0)
    health = client.get("/api/health")
    if health.status_code != 200:
        print("Orbit API is not reachable:", health.status_code, health.text, file=sys.stderr)
        return 1

    login = client.post("/api/auth/login", json={"email": args.email, "password": args.password})
    if login.status_code == 200:
        print(f"Signed in as {args.email}")
    else:
        reg = client.post(
            "/api/auth/register",
            json={"email": args.email, "password": args.password, "display_name": "Demo User"},
        )
        if reg.status_code not in (200, 201):
            print("Could not create demo user:", reg.status_code, reg.text, file=sys.stderr)
            return 1
        print(f"Created demo user {args.email}")

    csrf = client.cookies.get("orbit_csrf") or ""
    headers = {"X-CSRF-Token": csrf}

    # Project
    projects = client.get("/api/projects").json()["projects"]
    project = next((p for p in projects if p["name"] == "Robotics Market Watch"), None)
    if not project:
        project = client.post(
            "/api/projects",
            json={
                "name": "Robotics Market Watch",
                "description": "Track robotics companies, product portfolios and publicly available pricing with sourced research.",
            },
            headers=headers,
        ).json()["project"]
        print("Created project:", project["id"])

    # Durable long-term memories (user-approved preferences / project context)
    existing_memories = client.get("/api/memory").json()["memories"]
    if not any("Prefer sourced reports" in m["content"] for m in existing_memories):
        r = client.post(
            "/api/memory",
            json={
                "content": "Prefer sourced reports with clear pricing caveats; label missing or unverified pricing rather than estimating it.",
                "project_id": project["id"],
            },
            headers=headers,
        )
        print("Added preference memory:", r.status_code)
    if not any("Robotics Market Watch tracks" in m["content"] for m in existing_memories):
        r = client.post(
            "/api/memory",
            json={
                "content": "Robotics Market Watch tracks industrial, collaborative and humanoid robotics companies with their product focus and public pricing.",
                "project_id": project["id"],
            },
            headers=headers,
        )
        print("Added project memory:", r.status_code)

    # One real completed task so the workspace has a durable artifact and history.
    tasks = client.get("/api/tasks", params={"q": "Seed brief"}).json()["tasks"]
    if not tasks:
        r = client.post(
            "/api/tasks",
            json={
                "objective": "Prepare a project status brief for the Orbit MVP and deliver a Markdown report.",
                "project_id": project["id"],
            },
            headers=headers,
        )
        if r.status_code != 201:
            print("Could not start seed task:", r.status_code, r.text, file=sys.stderr)
            return 1
        task_id = r.json()["id"]
        print("Started seed report task:", task_id)
        for _ in range(120):
            detail = client.get(f"/api/tasks/{task_id}").json()
            if detail["status"] in ("completed", "failed", "cancelled"):
                print("Seed task finished with status:", detail["status"], "-", detail.get("result_summary"))
                break
            time.sleep(0.25)
    else:
        print("Seed report task already exists")

    print("\nDemo credentials:")
    print("  email:", args.email)
    print("  password:", args.password)
    print("Open the dashboard at http://localhost:3010/login")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
