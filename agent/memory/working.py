"""Working memory: task-scoped intermediate context with expiry."""
from __future__ import annotations

from ..database.repository import Repository
from ..utils import iso, iso_after, redact_text


def save_working_note(
    repo: Repository,
    *,
    user_id: str,
    task_id: str,
    project_id: str | None,
    content: str,
    metadata: dict | None = None,
    ttl_seconds: int = 7 * 24 * 3600,
) -> dict:
    return repo.create_memory(
        user_id,
        "working",
        redact_text(content, limit=2000),
        project_id=project_id,
        source_task_id=task_id,
        metadata=metadata,
        expires_at=iso_after(ttl_seconds),
        dedupe=False,
    )
