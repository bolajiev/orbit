"""Small shared helpers: UTC timestamps, redaction, slugs, JSON."""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utcnow_iso() -> str:
    return iso(utcnow())


def iso_after(seconds: float) -> str:
    return iso(utcnow() + timedelta(seconds=seconds))


def parse_iso(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


def json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def json_loads(value: str | None, default: Any = None) -> Any:
    if value is None or value == "":
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def truncate(text: str, limit: int, suffix: str = "…") -> str:
    if text is None:
        return ""
    text = str(text)
    if len(text) <= limit:
        return text
    if limit <= len(suffix):
        return text[:limit]
    return text[: limit - len(suffix)].rstrip() + suffix


def slugify(text: str, max_len: int = 60) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return (slug or "report")[:max_len].rstrip("-")


_SECRET_PATTERNS = [
    re.compile(r"(?i)(authorization\s*:\s*bearer\s+)[A-Za-z0-9._~+/=-]+"),
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(r"(?i)((?:api[_-]?key|token|secret|password)\s*[=:]\s*)[^\s,;\"']+"),
    re.compile(r"\b(?:sk|pk|ghp|gho|ghs|ghu|xoxb|xoxp|spr)[-_][A-Za-z0-9_-]{10,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
]


_CREDENTIAL_ASSIGNMENT = re.compile(
    r"(?i)\b(?:password|passwd|secret|api[_ -]?key|access[_ -]?token|auth[_ -]?token|client[_ -]?secret)"
    r"\s*[:=]\s*[^\s,;]{3,}"
)
_CREDENTIAL_TOKEN = re.compile(
    r"(?i)(?:\bsk-[A-Za-z0-9_-]{16,}|\bgh[pousr]_[A-Za-z0-9]{20,}|\bxox[baprs]-[A-Za-z0-9-]{10,}"
    r"|\beyJ[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{8,})"
)
_CREDENTIAL_PEM = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")


def contains_secret(text: str) -> bool:
    """Detect obvious credentials that must never enter memory or logs."""
    if not text:
        return False
    return bool(
        _CREDENTIAL_ASSIGNMENT.search(text)
        or _CREDENTIAL_TOKEN.search(text)
        or _CREDENTIAL_PEM.search(text)
    )


def redact_text(text: str, limit: int | None = 2000) -> str:
    """Remove common secret shapes from arbitrary text before logging/display."""
    if text is None:
        return ""
    cleaned = str(text)
    for pattern in _SECRET_PATTERNS:
        if pattern.groups:
            cleaned = pattern.sub(lambda m: m.group(1) + "[REDACTED]", cleaned)
        else:
            cleaned = pattern.sub("[REDACTED]", cleaned)
    if limit is not None:
        cleaned = truncate(cleaned, limit)
    return cleaned


def redact_mapping(value: Any, *, depth: int = 0) -> Any:
    """Recursively redact keys that commonly hold credentials."""
    if depth > 6:
        return "[TRUNCATED]"
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            kl = str(k).lower()
            if any(s in kl for s in ("token", "secret", "password", "authorization", "cookie", "api_key", "apikey")):
                out[str(k)] = "[REDACTED]"
            else:
                out[str(k)] = redact_mapping(v, depth=depth + 1)
        return out
    if isinstance(value, list):
        return [redact_mapping(v, depth=depth + 1) for v in value[:50]]
    if isinstance(value, str):
        return redact_text(value, limit=4000)
    return value
