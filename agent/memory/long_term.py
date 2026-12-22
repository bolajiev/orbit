"""Long-term memory: user-approved preferences, facts and project context."""
from __future__ import annotations

from ..database.repository import Repository
from ..errors import ErrorCode, OrbitError
from ..utils import contains_secret


def create_long_term_memory(
    repo: Repository,
    *,
    user_id: str,
    content: str,
    project_id: str | None = None,
    source_task_id: str | None = None,
    metadata: dict | None = None,
) -> dict:
    content = (content or "").strip()
    if len(content) < 3:
        raise OrbitError(ErrorCode.VALIDATION_ERROR, "Memory content is too short.")
    if len(content) > 4000:
        raise OrbitError(ErrorCode.VALIDATION_ERROR, "Memory content is too long (max 4000 characters).")
    if contains_secret(content):
        raise OrbitError(
            ErrorCode.VALIDATION_ERROR,
            "Credentials and secrets cannot be stored in memory.",
        )
    return repo.create_memory(
        user_id,
        "long_term",
        content,
        project_id=project_id,
        source_task_id=source_task_id,
        metadata=metadata,
    )
