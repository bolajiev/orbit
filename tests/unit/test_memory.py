from __future__ import annotations

import pytest

from agent.database.db import Database
from agent.database.repository import Repository
from agent.errors import ErrorCode, OrbitError
from agent.memory.manager import MemoryManager
from agent.memory.retrieval import retrieve_relevant_memories
from agent.utils import iso_after


def test_memory_retrieval_scoping_ranking_and_fts(tmp_path):
    db = Database(tmp_path / "m.db")
    repo = Repository(db)
    mem = MemoryManager(repo)
    alice = repo.create_user("alice@example.com", "h", "Alice")
    bob = repo.create_user("bob@example.com", "h", "Bob")
    p1 = repo.create_project(alice["id"], "Robotics", "Robotics research")
    p2 = repo.create_project(alice["id"], "Unrelated", "Other project")
    bp = repo.create_project(bob["id"], "Bob project", "Bob")
    t_alice = repo.create_task(alice["id"], "Research robotics companies pricing", p1["id"])
    t_bob = repo.create_task(bob["id"], "Bob secret task", bp["id"])

    m1 = mem.create_user_memory(alice["id"], "Prefer robotics reports to include pricing caveats and cited sources.", project_id=p1["id"])
    m2 = mem.create_user_memory(alice["id"], "User prefers concise reports overall.")
    m3 = mem.create_user_memory(alice["id"], "Zephyr project uses encrypted zebra storage.", project_id=p2["id"])
    m4 = mem.create_user_memory(bob["id"], "Robotics pricing secrets for Bob only.", project_id=bp["id"])
    ep = repo.create_memory(
        alice["id"],
        "episodic",
        "Earlier task: compared robotics companies and pricing sources.",
        project_id=p1["id"],
        source_task_id=t_alice["id"],
    )
    working = repo.create_memory(
        alice["id"],
        "working",
        "Temporary robotics note",
        project_id=p1["id"],
        source_task_id=t_alice["id"],
        expires_at=iso_after(60),
    )

    # Project-scoped retrieval: only same project or user-level memories, never other projects/users.
    ctx = retrieve_relevant_memories(
        repo, user_id=alice["id"], task_id=repo.create_task(alice["id"], "New briefing")["id"],
        objective="Prepare robotics pricing report", project_id=p1["id"], limit=6
    )
    ids = [m["id"] for m in ctx["memories"]]
    assert m1["id"] in ids and m2["id"] in ids  # project memory + user-level preference
    assert m3["id"] not in ids  # unrelated project not exposed
    assert m4["id"] not in ids  # another user's memory never exposed
    assert working["id"] not in ids  # working memory isn't durable retrieval
    assert ep["id"] in ids  # related episode
    assert ids.index(m1["id"]) < ids.index(ep["id"])  # stronger project+overlap ranks above episode
    assert ctx["context_text"].startswith("- [")
    assert len(ctx["context_text"]) <= 2400

    # Without a project, only user-level memories are in scope.
    ctx2 = retrieve_relevant_memories(
        repo, user_id=alice["id"], task_id=None, objective="concise reports", project_id=None, limit=6
    )
    assert [m["id"] for m in ctx2["memories"]] == [m2["id"]]

    # FTS + deletion
    found = mem.list(alice["id"], q="robotics")
    assert {m["id"] for m in found} >= {m1["id"], ep["id"]}
    assert mem.delete(alice["id"], ep["id"]) is True
    assert mem.get(alice["id"], ep["id"]) is None
    assert ep["id"] not in {m["id"] for m in mem.list(alice["id"], q="pricing sources")}
    assert mem.delete(bob["id"], m1["id"]) is False  # ownership

    # Secrets rejected (token assembled at runtime so scanners don't flag a fixture)
    fake_token = "sk-" + "1234567890" + "abcdefghijklmnop"
    with pytest.raises(OrbitError) as exc:
        mem.create_user_memory(alice["id"], f"My api_key={fake_token} should not be stored")
    assert exc.value.code == ErrorCode.VALIDATION_ERROR
    with pytest.raises(OrbitError):
        repo.create_memory(alice["id"], "long_term", "password=hunter2 super secret")
    db.close()
