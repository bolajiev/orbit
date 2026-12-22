from __future__ import annotations

import json

from agent.errors import ErrorCode, ToolError
from tests.helpers import make_settings, register_user, run_app, start_task, wait_task
from agent.utils import utcnow_iso


def _stub_fetch_result():
    return {
        "query": "robotics",
        "fetched_at": utcnow_iso(),
        "documents": [
            {
                "source_id": "src_1",
                "title": "Stub Robotics",
                "url": "https://example.com/robotics",
                "domain": "example.com",
                "retrieved_at": utcnow_iso(),
                "status": "ok",
                "summary": "Stub Robotics builds warehouse robots.",
                "claims": ["Stub Robotics builds warehouse robots."],
                "pricing_mentions": [],
                "excerpt": "Stub Robotics builds warehouse robots.",
            }
        ],
        "succeeded": 1,
        "failed": 0,
        "note": "Stub data for retry test.",
    }


def _stub_search_result():
    return {
        "query": "robotics companies product portfolio",
        "provider": "stub",
        "retrieved_at": utcnow_iso(),
        "sources": [
            {
                "id": "src_1",
                "title": "Stub Robotics",
                "url": "https://example.com/robotics",
                "domain": "example.com",
                "snippet": "Stub Robotics builds warehouse robots.",
                "retrieved_at": utcnow_iso(),
            }
        ],
    }


def test_transient_tool_failure_retries_then_succeeds(tmp_path):
    settings = make_settings(tmp_path)
    with run_app(settings) as (client, app):
        auth = register_user(client, email="retry-ok@example.com")
        rt = app.state.rt
        calls = {"n": 0}

        async def flaky_search(query, max_results=None):
            calls["n"] += 1
            if calls["n"] == 1:
                raise ToolError(ErrorCode.TOOL_TIMEOUT, "Search timed out transiently.", retryable=True)
            return _stub_search_result()

        async def fetch_stub(sources, *, max_pages=3, focus=None, query=None):
            return _stub_fetch_result()

        rt.research.search = flaky_search  # type: ignore[method-assign]
        rt.research.fetch_sources = fetch_stub  # type: ignore[method-assign]
        task = start_task(client, auth, "Research robotics companies, compare products and pricing, and create a sourced report")
        done = wait_task(client, task["id"], timeout=20)
        assert done["status"] == "completed", done.get("error_message")
        search_step = next(s for s in done["steps"] if s["tool_name"] == "research.search")
        assert search_step["status"] == "completed" and search_step["attempt_count"] == 2
        assert calls["n"] == 2
        events = client.get(f"/api/tasks/{task['id']}/events/history").json()["events"]
        types = [e["event_type"] for e in events]
        assert "task.retry.started" in types
        assert types.count("task.step.started") == len(done["steps"]) + 1
        retry_ev = next(e for e in events if e["event_type"] == "task.retry.started")
        assert retry_ev["payload"]["error_code"] == "TOOL_TIMEOUT"
        assert retry_ev["payload"]["attempt"] == 1
        # Report artifact was still produced with the recovered research result.
        assert done["artifacts"] and done["artifacts"][0]["size_bytes"] > 200


def test_retry_attempts_are_bounded_and_task_fails_cleanly(tmp_path):
    settings = make_settings(tmp_path, max_attempts=2)
    with run_app(settings) as (client, app):
        auth = register_user(client, email="retry-fail@example.com")
        rt = app.state.rt
        calls = {"n": 0}

        async def always_transient(query, max_results=None):
            calls["n"] += 1
            raise ToolError(ErrorCode.TOOL_TIMEOUT, "Search timed out transiently.", retryable=True)

        async def fetch_should_not_run(*args, **kwargs):
            raise AssertionError("fetch should not run after research.search failed")

        rt.research.search = always_transient  # type: ignore[method-assign]
        rt.research.fetch_sources = fetch_should_not_run  # type: ignore[method-assign]
        task = start_task(client, auth, "Research robotics companies, compare products and pricing, and create a sourced report")
        failed = wait_task(client, task["id"], timeout=20)
        assert failed["status"] == "failed"
        assert failed["error_code"] == "TOOL_TIMEOUT"
        search_step = next(s for s in failed["steps"] if s["tool_name"] == "research.search")
        assert search_step["status"] == "failed" and search_step["attempt_count"] == 2
        assert calls["n"] == 2
        # Remaining steps were never started after the failure.
        later = [s for s in failed["steps"] if s["sequence"] > search_step["sequence"]]
        assert later and all(s["status"] == "pending" and s["attempt_count"] == 0 for s in later)
        events = client.get(f"/api/tasks/{task['id']}/events/history").json()["events"]
        types = [e["event_type"] for e in events]
        assert types.count("task.retry.started") == 1
        assert types[-1] == "task.failed"
        failed_ev = [e for e in events if e["event_type"] == "task.failed"][-1]
        assert failed_ev["payload"]["code"] == "TOOL_TIMEOUT"
        assert "transient" in failed_ev["payload"]["message"].lower()


def test_non_retryable_tool_error_does_not_retry(tmp_path):
    settings = make_settings(tmp_path, max_attempts=3)
    with run_app(settings) as (client, app):
        auth = register_user(client, email="no-retry@example.com")
        rt = app.state.rt
        calls = {"n": 0}

        async def bad_request(query, max_results=None):
            calls["n"] += 1
            raise ToolError(ErrorCode.TOOL_ARGUMENT_INVALID, "Search query is invalid.", retryable=False)

        rt.research.search = bad_request  # type: ignore[method-assign]
        task = start_task(client, auth, "Research robotics companies and create a sourced report")
        failed = wait_task(client, task["id"], timeout=10)
        assert failed["status"] == "failed" and failed["error_code"] == "TOOL_ARGUMENT_INVALID"
        assert calls["n"] == 1
        step = next(s for s in failed["steps"] if s["tool_name"] == "research.search")
        assert step["attempt_count"] == 1
        events = client.get(f"/api/tasks/{task['id']}/events/history").json()["events"]
        assert not any(e["event_type"] == "task.retry.started" for e in events)
