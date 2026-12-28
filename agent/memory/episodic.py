"""Episodic memory: completed task outcomes, dates and lessons."""
from __future__ import annotations

from ..database.repository import Repository
from ..utils import redact_text, truncate


def record_task_episode(
    repo: Repository,
    *,
    user_id: str,
    task_id: str,
    project_id: str | None,
    objective: str,
    status: str,
    summary: str,
    tool_names: list[str],
    artifact_ids: list[str],
) -> dict:
    content = (
        f"Task {status}: {truncate(objective, 200)} — "
        f"{truncate(summary or 'No summary recorded.', 700)}"
    )
    metadata = {
        "outcome": status,
        "tools": tool_names,
        "artifact_ids": artifact_ids,
    }
    return repo.create_memory(
        user_id,
        "episodic",
        redact_text(content, limit=1200),
        project_id=project_id,
        source_task_id=task_id,
        metadata=metadata,
        dedupe=False,
    )
