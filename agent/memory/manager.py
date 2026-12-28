"""Memory manager facade used by tools, API routes and the planner."""
from __future__ import annotations

from typing import Any

from ..database.repository import Repository
from . import episodic, long_term, retrieval, working


class MemoryManager:
    def __init__(self, repo: Repository) -> None:
        self.repo = repo

    def list(
        self,
        user_id: str,
        *,
        q: str | None = None,
        memory_type: str | None = None,
        project_id: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        return self.repo.list_memories(
            user_id, q=q, memory_type=memory_type, project_id=project_id, limit=limit
        )

    def get(self, user_id: str, memory_id: str) -> dict | None:
        return self.repo.get_memory(user_id, memory_id)

    def delete(self, user_id: str, memory_id: str) -> bool:
        return self.repo.delete_memory(user_id, memory_id)

    def create_user_memory(
        self, user_id: str, content: str, *, project_id: str | None = None
    ) -> dict:
        return long_term.create_long_term_memory(
            self.repo,
            user_id=user_id,
            content=content,
            project_id=project_id,
            metadata={"origin": "user_dashboard"},
        )

    def retrieve_before_planning(
        self,
        *,
        user_id: str,
        task_id: str,
        objective: str,
        project_id: str | None,
    ) -> dict[str, Any]:
        return retrieval.retrieve_relevant_memories(
            self.repo,
            user_id=user_id,
            task_id=task_id,
            objective=objective,
            project_id=project_id,
        )

    def save_working(
        self, *, user_id: str, task_id: str, project_id: str | None, content: str, metadata: dict | None = None
    ) -> dict:
        return working.save_working_note(
            self.repo,
            user_id=user_id,
            task_id=task_id,
            project_id=project_id,
            content=content,
            metadata=metadata,
        )

    def record_episode(
        self,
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
        return episodic.record_task_episode(
            self.repo,
            user_id=user_id,
            task_id=task_id,
            project_id=project_id,
            objective=objective,
            status=status,
            summary=summary,
            tool_names=tool_names,
            artifact_ids=artifact_ids,
        )

    def save_approved_fact(
        self, user_id: str, content: str, *, project_id: str | None, source_task_id: str | None
    ) -> dict:
        return long_term.create_long_term_memory(
            self.repo,
            user_id=user_id,
            content=content,
            project_id=project_id,
            source_task_id=source_task_id,
            metadata={"origin": "task_tool"},
        )
