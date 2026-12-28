from __future__ import annotations

import asyncio
import json
import time
import uuid

import pytest

from agent.database.db import Database
from agent.database.repository import Repository
from agent.errors import ErrorCode, OrbitError
from agent.model.client import ModelClient, extract_json
from tests.helpers import StubServer, make_settings


def _fake_model_key() -> str:
    # Constructed at runtime so secret scanners do not mistake a test fixture for a real key.
    return "test-" + "dummy-" + "model-token"


def _model_setup(tmp_path, stub: StubServer, **overrides):
    settings = make_settings(
        tmp_path,
        model_base_url=stub.base_url + "/v1",
        model_name="stub-model",
        model_api_key=_fake_model_key(),
        model_timeout_seconds=overrides.pop("model_timeout_seconds", 3),
        model_max_retries=overrides.pop("model_max_retries", 1),
        model_input_cost_per_mtok=1.0,
        model_output_cost_per_mtok=2.0,
        max_model_tokens_per_task=overrides.pop("max_model_tokens_per_task", 100000),
        **overrides,
    )
    db = Database(settings.db_path)
    repo = Repository(db)
    user = repo.create_user(f"m-{uuid.uuid4().hex[:8]}@example.com", "h", "M")
    task = repo.create_task(user["id"], "Model test task")
    client = ModelClient(settings, repo)
    return settings, db, repo, user, task, client


def test_extract_json_handles_fences_and_text():
    assert extract_json('{"a": 1}') == {"a": 1}
    assert extract_json('```json\n{"a": [1,2]}\n```') == {"a": [1, 2]}
    assert extract_json('Here you go: {"ok": true} trailing') == {"ok": True}
    with pytest.raises(ValueError):
        extract_json("not json at all")


def test_chat_json_structured_usage_and_cost_recording(tmp_path):
    with StubServer() as stub:
        seen = {}

        def handler(req):
            seen["payload"] = json.loads(req["body"])
            seen["auth"] = req["headers"].get("authorization")
            return {
                "choices": [{"message": {"content": '{"plan": "ok"}'}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 50},
            }

        stub.route("POST", "/v1/chat/completions", handler)
        settings, db, repo, user, task, client = _model_setup(tmp_path, stub)
        resp = asyncio.run(
            client.chat_json(
                [{"role": "user", "content": "hi"}],
                schema={"type": "object"},
                task_id=task["id"],
                user_id=user["id"],
            )
        )
        assert resp.json_data == {"plan": "ok"}
        assert resp.prompt_tokens == 100 and resp.completion_tokens == 50
        assert resp.total_tokens == 150
        assert resp.estimated_cost == pytest.approx(100 / 1e6 * 1.0 + 50 / 1e6 * 2.0)
        assert resp.provider == "local-openai-compatible"
        assert seen["payload"]["model"] == "stub-model"
        assert seen["payload"]["response_format"]["type"] == "json_schema"
        assert seen["auth"] == "Bearer " + _fake_model_key()
        usage = repo.task_usage(task["id"])
        assert usage["input_tokens"] == 100 and usage["output_tokens"] == 50
        assert usage["estimated_cost"] == pytest.approx(resp.estimated_cost)
        db.close()


def test_chat_falls_back_when_structured_output_unsupported(tmp_path):
    with StubServer() as stub:
        calls = []

        def handler(req):
            payload = json.loads(req["body"])
            calls.append(payload)
            if "response_format" in payload and payload["response_format"].get("type") == "json_schema":
                return 400, {"Content-Type": "application/json"}, json.dumps({"error": "response_format json_schema unsupported"})
            return {"choices": [{"message": {"content": '{"ok": true}'}}], "usage": {"prompt_tokens": 5, "completion_tokens": 2}}

        stub.route("POST", "/v1/chat/completions", handler)
        settings, db, repo, user, task, client = _model_setup(tmp_path, stub)
        resp = asyncio.run(client.chat_json([{"role": "user", "content": "hi"}], schema={"type": "object"}))
        assert resp.json_data == {"ok": True}
        assert len(calls) == 2
        assert "response_format" not in calls[1] or calls[1]["response_format"]["type"] != "json_schema"
        db.close()


def test_chat_retries_transient_errors_and_parses_tool_calls(tmp_path):
    with StubServer() as stub:
        state = {"n": 0}

        def handler(req):
            state["n"] += 1
            if state["n"] == 1:
                return 500, {"Content-Type": "application/json"}, json.dumps({"error": "boom"})
            return {
                "choices": [
                    {
                        "message": {
                            "content": None,
                            "tool_calls": [
                                {"id": "call_1", "type": "function", "function": {"name": "research.search", "arguments": '{"query": "robotics"}'}}
                            ],
                        },
                        "finish_reason": "tool_calls",
                    }
                ],
                "usage": {"prompt_tokens": 3, "completion_tokens": 4},
            }

        stub.route("POST", "/v1/chat/completions", handler)
        settings, db, repo, user, task, client = _model_setup(tmp_path, stub)
        resp = asyncio.run(client.chat([{"role": "user", "content": "hi"}]))
        assert state["n"] == 2
        assert resp.tool_calls == [{"id": "call_1", "name": "research.search", "arguments": {"query": "robotics"}}]
        db.close()


def test_chat_timeout_invalid_json_and_budget(tmp_path):
    with StubServer() as stub:
        def slow(req):
            time.sleep(1.2)
            return {"choices": [{"message": {"content": "{}"}}]}

        stub.route("POST", "/v1/chat/completions", slow)
        settings, db, repo, user, task, client = _model_setup(
            tmp_path, stub, model_timeout_seconds=1, model_max_retries=0
        )
        with pytest.raises(OrbitError) as exc:
            asyncio.run(client.chat([{"role": "user", "content": "hi"}]))
        assert exc.value.code == ErrorCode.MODEL_TIMEOUT and exc.value.retryable is True
        db.close()

    with StubServer() as stub2:
        stub2.route("POST", "/v1/chat/completions", {"choices": [{"message": {"content": "definitely not json"}}]})
        settings, db, repo, user, task, client = _model_setup(tmp_path, stub2)
        with pytest.raises(OrbitError) as exc:
            asyncio.run(client.chat_json([{"role": "user", "content": "hi"}]))
        assert exc.value.code == ErrorCode.MODEL_INVALID_OUTPUT
        db.close()

    with StubServer() as stub3:
        stub3.route("POST", "/v1/chat/completions", {"choices": [{"message": {"content": "{}"}}]})
        settings, db, repo, user, task, client = _model_setup(tmp_path, stub3, max_model_tokens_per_task=10)
        repo.add_usage_record(task["id"], user["id"], "stub", "m", 8, 5, 0.0)
        with pytest.raises(OrbitError) as exc:
            asyncio.run(client.chat([{"role": "user", "content": "hi"}], task_id=task["id"]))
        assert exc.value.code == ErrorCode.TASK_LIMIT_REACHED
        assert stub3.requests == []
        db.close()


def test_unconfigured_client_and_streaming(tmp_path):
    settings = make_settings(tmp_path)
    client = ModelClient(settings)
    assert not client.configured
    with pytest.raises(OrbitError) as exc:
        asyncio.run(client.chat([{"role": "user", "content": "hi"}]))
    assert exc.value.code == ErrorCode.MODEL_UNAVAILABLE

    with StubServer() as stub:
        body = (
            'data: {"choices":[{"delta":{"content":"Hello "}}]}\n\n'
            'data: {"choices":[{"delta":{"content":"Orbit"}}],"usage":{"prompt_tokens":4,"completion_tokens":2}}\n\n'
            "data: [DONE]\n\n"
        )

        def handler(req):
            return 200, {"Content-Type": "text/event-stream"}, body

        stub.route("POST", "/v1/chat/completions", handler)
        settings2, db, repo, user, task, client2 = _model_setup(tmp_path, stub)

        async def collect():
            out = []
            async for chunk in client2.stream_text([{"role": "user", "content": "hi"}], task_id=task["id"], user_id=user["id"]):
                out.append(chunk)
            return out

        chunks = asyncio.run(collect())
        assert chunks == ["Hello ", "Orbit"]
        assert repo.task_usage(task["id"])["input_tokens"] == 4
        db.close()
