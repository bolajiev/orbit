"""Bounded memory retrieval before planning.

Ranking combines token overlap with the objective, project scope, memory type
and recency.  Only memories owned by the requesting user within the task's
project scope (same project or user-level) are considered.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from typing import Any

from ..database.repository import Repository
from ..utils import parse_iso, truncate

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "your", "you", "our", "are",
    "was", "were", "will", "would", "should", "could", "have", "has", "had", "about", "what",
    "when", "where", "which", "who", "whom", "how", "why", "then", "than", "them", "they",
    "their", "its", "it's", "a", "an", "to", "of", "in", "on", "at", "by", "as", "or", "is",
    "be", "do", "does", "did", "can", "may", "might", "must", "not", "no", "yes", "please",
    "using", "use", "make", "create", "prepare", "report", "task", "objective", "orbit",
}


def tokens(text: str) -> set[str]:
    return {
        t
        for t in re.findall(r"[a-zA-Z0-9][a-zA-Z0-9_-]{1,}", (text or "").lower())
        if t not in STOPWORDS and len(t) >= 2
    }


def _recency_score(created_at: str) -> float:
    try:
        dt = parse_iso(created_at)
        age_days = max((datetime.now(timezone.utc) - dt).total_seconds() / 86400.0, 0.0)
        return 0.35 * math.exp(-age_days / 30.0)
    except Exception:
        return 0.0


def retrieve_relevant_memories(
    repo: Repository,
    *,
    user_id: str,
    task_id: str | None,
    objective: str,
    project_id: str | None,
    limit: int = 6,
    max_chars_per_memory: int = 380,
    max_total_chars: int = 2200,
) -> dict[str, Any]:
    objective_tokens = tokens(objective)
    candidates = repo.memory_candidates(user_id, project_id=project_id, limit=200)
    scored: list[tuple[float, dict[str, Any]]] = []
    for mem in candidates:
        if task_id and mem.get("source_task_id") == task_id:
            continue
        mem_tokens = tokens(mem["content"])
        overlap = len(objective_tokens & mem_tokens)
        mtype = mem["memory_type"]
        if mtype == "episodic" and overlap == 0:
            continue
        score = 0.0
        if overlap:
            score += min(overlap, 6) * 0.55
        if project_id and mem.get("project_id") == project_id:
            score += 0.9
        if mtype == "long_term":
            score += 0.35 if (overlap or mem.get("project_id") == project_id or mem.get("project_id") is None) else 0.1
        elif mtype == "episodic":
            score += 0.15
        score += _recency_score(mem["created_at"])
        # User-level long-term memories stay low-weight unless they share terms.
        if mem.get("project_id") is None and overlap == 0 and mtype == "long_term":
            score = max(score, 0.25)
        scored.append((score, mem))
    scored.sort(key=lambda pair: (pair[0], pair[1]["created_at"]), reverse=True)

    selected: list[dict[str, Any]] = []
    episodic_count = 0
    total_chars = 0
    for score, mem in scored:
        if len(selected) >= limit:
            break
        if mem["memory_type"] == "episodic":
            if episodic_count >= 2:
                continue
            episodic_count += 1
        content = truncate(mem["content"], max_chars_per_memory)
        if total_chars + len(content) > max_total_chars and selected:
            continue
        total_chars += len(content)
        selected.append(
            {
                "id": mem["id"],
                "memory_type": mem["memory_type"],
                "content": content,
                "project_id": mem.get("project_id"),
                "source_task_id": mem.get("source_task_id"),
                "created_at": mem["created_at"],
                "score": round(score, 3),
            }
        )
    lines = []
    for m in selected:
        lines.append(f"- [{m['memory_type']}] {m['content']} (memory_id={m['id']})")
    context_text = "\n".join(lines) if lines else "No relevant memories found."
    return {"memories": selected, "context_text": context_text, "count": len(selected)}
