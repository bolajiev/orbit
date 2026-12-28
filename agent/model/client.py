"""Provider-neutral OpenAI-compatible chat completions client.

* configurable base URL, model name, and optional API key (from env only)
* structured JSON output with schema hint where supported
* tool-call parsing
* request timeout and bounded retries with backoff
* token / cost recording when the provider reports usage
* streaming helper for user-facing text where useful
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Optional
from urllib.parse import urlparse

import httpx

from ..database.repository import Repository
from ..errors import ErrorCode, OrbitError
from ..utils import redact_text, utcnow_iso

log = logging.getLogger("orbit.model")


@dataclass
class ModelResponse:
    text: str
    json_data: Any = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    finish_reason: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    estimated_cost: float | None = None
    provider: str | None = None
    model: str | None = None

    @property
    def total_tokens(self) -> int:
        return (self.prompt_tokens or 0) + (self.completion_tokens or 0)


def extract_json(text: str) -> Any:
    """Parse JSON from plain text or a fenced/bracketed model response."""
    if text is None:
        raise ValueError("empty model output")
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    try:
        return json.loads(cleaned)
    except ValueError:
        pass
    decoder = json.JSONDecoder()
    for idx, ch in enumerate(cleaned):
        if ch not in "{[":
            continue
        try:
            value, _ = decoder.raw_decode(cleaned[idx:])
            return value
        except ValueError:
            continue
    raise ValueError("no valid JSON object found in model output")


class ModelClient:
    def __init__(self, settings: Any, repo: Repository | None = None) -> None:
        self.settings = settings
        self.repo = repo

    @property
    def configured(self) -> bool:
        return self.settings.llm_enabled

    @property
    def provider_name(self) -> str:
        if not self.settings.model_base_url:
            return "none"
        host = urlparse(self.settings.model_base_url).hostname or "custom"
        if "openrouter" in host:
            return "openrouter"
        if "openai" in host:
            return "openai"
        if host in ("localhost", "127.0.0.1", "::1"):
            return "local-openai-compatible"
        return host

    def _estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        cost = (
            input_tokens / 1_000_000 * self.settings.model_input_cost_per_mtok
            + output_tokens / 1_000_000 * self.settings.model_output_cost_per_mtok
        )
        return round(max(cost, 0.0), 8)

    def _budget_check(self, task_id: str | None) -> None:
        if not self.repo or not task_id:
            return
        usage = self.repo.task_usage(task_id)
        total_tokens = usage["input_tokens"] + usage["output_tokens"]
        if total_tokens >= self.settings.max_model_tokens_per_task:
            raise OrbitError(
                ErrorCode.TASK_LIMIT_REACHED,
                "Model token budget for this task has been reached.",
                task_id=task_id,
            )
        if usage["estimated_cost"] >= self.settings.max_cost_per_task_usd:
            raise OrbitError(
                ErrorCode.TASK_LIMIT_REACHED,
                "Model cost budget for this task has been reached.",
                task_id=task_id,
            )

    def _record_usage(
        self,
        *,
        task_id: str | None,
        user_id: str | None,
        input_tokens: int | None,
        output_tokens: int | None,
        cost: float | None,
    ) -> None:
        if not self.repo or task_id is None:
            return
        if input_tokens is None and output_tokens is None:
            return
        try:
            self.repo.add_usage_record(
                task_id,
                user_id,
                self.provider_name,
                self.settings.model_name,
                input_tokens,
                output_tokens,
                cost,
            )
        except Exception as exc:  # pragma: no cover - usage accounting must not break calls
            log.warning("Failed to record model usage: %s", type(exc).__name__)

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.settings.model_api_key:
            headers["Authorization"] = f"Bearer {self.settings.model_api_key}"
        return headers

    async def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        json_schema: dict[str, Any] | None = None,
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1800,
        timeout: float | None = None,
        task_id: str | None = None,
        user_id: str | None = None,
    ) -> ModelResponse:
        if not self.configured:
            raise OrbitError(
                ErrorCode.MODEL_UNAVAILABLE,
                "No model provider is configured for this Orbit runtime.",
            )
        self._budget_check(task_id)
        url = self.settings.model_base_url.rstrip("/") + "/chat/completions"
        if not url.startswith(("http://", "https://")):
            raise OrbitError(ErrorCode.MODEL_UNAVAILABLE, "Model base URL is invalid.")
        timeout_s = float(timeout or self.settings.model_timeout_seconds)
        max_retries = max(0, int(self.settings.model_max_retries))
        last_error: Exception | None = None
        format_mode: str | None = None
        if json_schema:
            format_mode = "json_schema"
        for attempt in range(max_retries + 1):
            payload: dict[str, Any] = {
                "model": self.settings.model_name,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if tools:
                payload["tools"] = tools
                payload["tool_choice"] = "auto"
            if format_mode == "json_schema" and json_schema:
                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {"name": "orbit_response", "strict": True, "schema": json_schema},
                }
            elif format_mode == "json_object":
                payload["response_format"] = {"type": "json_object"}
            try:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(timeout_s, connect=min(10.0, timeout_s)),
                    follow_redirects=False,
                    trust_env=False,
                ) as client:
                    resp = await client.post(url, headers=self._headers(), json=payload)
            except httpx.TimeoutException as exc:
                last_error = exc
                if attempt < max_retries:
                    await asyncio.sleep(min(0.5 * (2**attempt), 4.0))
                    continue
                raise OrbitError(
                    ErrorCode.MODEL_TIMEOUT,
                    "The model provider timed out.",
                    retryable=True,
                    task_id=task_id,
                ) from exc
            except httpx.HTTPError as exc:
                last_error = exc
                if attempt < max_retries:
                    await asyncio.sleep(min(0.5 * (2**attempt), 4.0))
                    continue
                raise OrbitError(
                    ErrorCode.MODEL_UNAVAILABLE,
                    "The model provider is currently unreachable.",
                    retryable=True,
                    task_id=task_id,
                ) from exc

            if resp.status_code in (400, 404, 422) and format_mode in ("json_schema", "json_object"):
                # Provider does not support this structured-output mode; degrade safely.
                body = resp.text.lower()
                if resp.status_code == 404 or "response_format" in body or "json_schema" in body or "unsupported" in body:
                    format_mode = "json_object" if format_mode == "json_schema" else None
                    continue
            if resp.status_code == 429 or resp.status_code >= 500:
                if attempt < max_retries:
                    delay = min(0.8 * (2**attempt), 6.0)
                    retry_after = resp.headers.get("retry-after")
                    if retry_after and retry_after.replace(".", "", 1).isdigit():
                        delay = min(float(retry_after), 8.0)
                    await asyncio.sleep(delay)
                    continue
                raise OrbitError(
                    ErrorCode.MODEL_UNAVAILABLE,
                    f"The model provider is temporarily unavailable (HTTP {resp.status_code}).",
                    retryable=True,
                    task_id=task_id,
                )
            if resp.status_code >= 400:
                detail = redact_text(resp.text[:300], limit=200)
                log.warning("Model request rejected status=%s", resp.status_code)
                raise OrbitError(
                    ErrorCode.MODEL_UNAVAILABLE,
                    f"The model provider rejected the request (HTTP {resp.status_code})."
                    + (f" {detail}" if detail else ""),
                    retryable=resp.status_code in (408, 409),
                    task_id=task_id,
                )
            try:
                data = resp.json()
                choice = data["choices"][0]
                message = choice.get("message") or {}
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                raise OrbitError(
                    ErrorCode.MODEL_INVALID_OUTPUT,
                    "The model provider returned an unexpected response shape.",
                    task_id=task_id,
                ) from exc
            content = message.get("content")
            if isinstance(content, list):
                content = "".join(
                    str(part.get("text", "")) for part in content if isinstance(part, dict)
                )
            text = content or ""
            tool_calls: list[dict[str, Any]] = []
            for call in message.get("tool_calls") or []:
                if not isinstance(call, dict):
                    continue
                fn = call.get("function") or {}
                raw_args = fn.get("arguments")
                args: Any = raw_args
                if isinstance(raw_args, str):
                    try:
                        args = json.loads(raw_args)
                    except ValueError:
                        args = {"_raw": raw_args}
                tool_calls.append(
                    {
                        "id": call.get("id"),
                        "name": fn.get("name"),
                        "arguments": args,
                    }
                )
            usage = data.get("usage") or {}
            prompt_tokens = usage.get("prompt_tokens") if isinstance(usage, dict) else None
            completion_tokens = usage.get("completion_tokens") if isinstance(usage, dict) else None
            prompt_tokens = int(prompt_tokens) if isinstance(prompt_tokens, (int, float)) else None
            completion_tokens = (
                int(completion_tokens) if isinstance(completion_tokens, (int, float)) else None
            )
            cost = None
            if prompt_tokens is not None or completion_tokens is not None:
                cost = self._estimate_cost(prompt_tokens or 0, completion_tokens or 0)
            self._record_usage(
                task_id=task_id,
                user_id=user_id,
                input_tokens=prompt_tokens,
                output_tokens=completion_tokens,
                cost=cost,
            )
            return ModelResponse(
                text=text,
                tool_calls=tool_calls,
                finish_reason=choice.get("finish_reason"),
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                estimated_cost=cost,
                provider=self.provider_name,
                model=self.settings.model_name,
            )
        raise OrbitError(
            ErrorCode.MODEL_UNAVAILABLE,
            "The model provider request failed.",
            retryable=True,
            task_id=task_id,
        ) from last_error

    async def chat_json(
        self,
        messages: list[dict[str, Any]],
        *,
        schema: dict[str, Any] | None = None,
        temperature: float = 0.1,
        max_tokens: int = 2200,
        task_id: str | None = None,
        user_id: str | None = None,
    ) -> ModelResponse:
        resp = await self.chat(
            messages,
            json_schema=schema,
            temperature=temperature,
            max_tokens=max_tokens,
            task_id=task_id,
            user_id=user_id,
        )
        try:
            resp.json_data = extract_json(resp.text)
        except ValueError as exc:
            raise OrbitError(
                ErrorCode.MODEL_INVALID_OUTPUT,
                "The model did not return valid JSON.",
                task_id=task_id,
            ) from exc
        return resp

    async def stream_text(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.3,
        max_tokens: int = 1200,
        task_id: str | None = None,
        user_id: str | None = None,
    ) -> AsyncIterator[str]:
        """Yield content deltas from an OpenAI-compatible streaming endpoint."""
        if not self.configured:
            raise OrbitError(ErrorCode.MODEL_UNAVAILABLE, "No model provider is configured.")
        self._budget_check(task_id)
        url = self.settings.model_base_url.rstrip("/") + "/chat/completions"
        payload = {
            "model": self.settings.model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        timeout_s = float(self.settings.model_timeout_seconds)
        prompt_tokens: int | None = None
        completion_tokens: int | None = None
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(timeout_s, connect=min(10.0, timeout_s)),
                follow_redirects=False,
                trust_env=False,
            ) as client:
                async with client.stream("POST", url, headers=self._headers(), json=payload) as resp:
                    if resp.status_code >= 400:
                        raise OrbitError(
                            ErrorCode.MODEL_UNAVAILABLE,
                            f"The model provider rejected the streaming request (HTTP {resp.status_code}).",
                            task_id=task_id,
                        )
                    async for line in resp.aiter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        chunk = line[5:].strip()
                        if chunk == "[DONE]":
                            break
                        try:
                            data = json.loads(chunk)
                        except ValueError:
                            continue
                        if isinstance(data.get("usage"), dict):
                            prompt_tokens = data["usage"].get("prompt_tokens", prompt_tokens)
                            completion_tokens = data["usage"].get("completion_tokens", completion_tokens)
                        choices = data.get("choices") or []
                        if choices:
                            delta = (choices[0].get("delta") or {}).get("content")
                            if delta:
                                yield delta
        except httpx.TimeoutException as exc:
            raise OrbitError(ErrorCode.MODEL_TIMEOUT, "The model provider timed out.", retryable=True) from exc
        except httpx.HTTPError as exc:
            raise OrbitError(ErrorCode.MODEL_UNAVAILABLE, "The model provider is unreachable.", retryable=True) from exc
        finally:
            if prompt_tokens is not None or completion_tokens is not None:
                cost = self._estimate_cost(prompt_tokens or 0, completion_tokens or 0)
                self._record_usage(
                    task_id=task_id,
                    user_id=user_id,
                    input_tokens=prompt_tokens,
                    output_tokens=completion_tokens,
                    cost=cost,
                )
