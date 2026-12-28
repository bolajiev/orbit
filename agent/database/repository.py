"""Repository layer: all SQLite persistence for Orbit."""
from __future__ import annotations

import logging
import re
import sqlite3
from typing import Any, Iterable, Optional

from ..errors import ErrorCode, OrbitError
from ..utils import contains_secret, iso, json_dumps, json_loads, new_id, utcnow, utcnow_iso
from .db import Database

log = logging.getLogger("orbit.repository")

TERMINAL_TASK_STATUSES = {"completed", "failed", "cancelled"}
ACTIVE_TASK_STATUSES = {"queued", "planning", "awaiting_approval", "running", "retrying"}


def _task(row: sqlite3.Row | None, *, detail: bool = False) -> dict | None:
    if row is None:
        return None
    d = dict(row)
    for raw_key, out_key, default in (
        ("interpreted_json", "interpreted", None),
        ("memory_context_json", "memory_context", None),
        ("plan_json", "plan", None),
    ):
        if raw_key in d:
            d[out_key] = json_loads(d.pop(raw_key), default)
    if "cancel_requested" in d:
        d["cancel_requested"] = bool(d["cancel_requested"])
    return d


def _step(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    d = dict(row)
    d["arguments"] = json_loads(d.pop("arguments_json", None), {})
    d["depends_on"] = json_loads(d.pop("depends_on_json", None), [])
    d["result"] = json_loads(d.pop("result_json", None), None)
    d["in_flight"] = bool(d.get("in_flight", 0))
    d["key"] = d.get("step_key")
    return d


def _event(row: sqlite3.Row) -> dict:
    d = dict(row)
    payload = json_loads(d.pop("payload_json", None), {})
    seq = d.pop("seq", None)
    return {
        "seq": int(seq) if seq is not None else d.get("id"),
        "id": d.get("id"),
        "task_id": d.get("task_id"),
        "event_type": d.get("event_type"),
        "payload": payload,
        "created_at": d.get("created_at"),
    }


def _memory(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    d = dict(row)
    d["metadata"] = json_loads(d.pop("metadata_json", None), None)
    return d


def _schedule(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    d = dict(row)
    d["task_template"] = json_loads(d.pop("task_template_json", None), {})
    d["enabled"] = bool(d["enabled"])
    return d


def _fts_tokens(query: str, limit: int = 8) -> list[str]:
    tokens = re.findall(r"[A-Za-z0-9]{2,}", query.lower())
    seen: list[str] = []
    for t in tokens:
        if t not in seen:
            seen.append(t)
    return seen[:limit]


class Repository:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------ users
    def create_user(self, email: str, password_hash: str, display_name: str | None = None) -> dict:
        uid = new_id("usr")
        now = utcnow_iso()
        try:
            with self.db.transaction() as conn:
                conn.execute(
                    "INSERT INTO users(id,email,password_hash,display_name,created_at) VALUES (?,?,?,?,?)",
                    (uid, email, password_hash, display_name, now),
                )
        except sqlite3.IntegrityError as exc:
            raise OrbitError(ErrorCode.CONFLICT, "An account with that email already exists.") from exc
        return self.get_user(uid)  # type: ignore[return-value]

    def get_user(self, user_id: str) -> dict | None:
        row = self.db.query_one("SELECT * FROM users WHERE id = ?", (user_id,))
        return dict(row) if row else None

    def get_user_by_email(self, email: str) -> dict | None:
        row = self.db.query_one("SELECT * FROM users WHERE email = ?", (email,))
        return dict(row) if row else None

    # --------------------------------------------------------------- sessions
    def create_session(
        self, session_id: str, user_id: str, csrf_token: str, expires_at: str
    ) -> None:
        now = utcnow_iso()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO sessions(id,user_id,csrf_token,created_at,expires_at) VALUES (?,?,?,?,?)",
                (session_id, user_id, csrf_token, now, expires_at),
            )

    def get_session(self, session_id: str) -> dict | None:
        row = self.db.query_one(
            "SELECT s.id AS session_id, s.user_id, s.csrf_token, s.created_at AS session_created_at, "
            "s.expires_at, u.id, u.email, u.display_name, u.created_at "
            "FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.id = ?",
            (session_id,),
        )
        return dict(row) if row else None

    def delete_session(self, session_id: str) -> None:
        self.db.execute("DELETE FROM sessions WHERE id = ?", (session_id,))

    def purge_expired_sessions(self, now_iso: str | None = None) -> None:
        self.db.execute("DELETE FROM sessions WHERE expires_at < ?", (now_iso or utcnow_iso(),))

    # --------------------------------------------------------------- projects
    def create_project(
        self, user_id: str, name: str, description: str | None = None
    ) -> dict:
        pid = new_id("prj")
        now = utcnow_iso()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO projects(id,user_id,name,description,created_at,updated_at) VALUES (?,?,?,?,?,?)",
                (pid, user_id, name, description, now, now),
            )
        return self.get_project(user_id, pid)  # type: ignore[return-value]

    def list_projects(self, user_id: str) -> list[dict]:
        rows = self.db.query_all(
            "SELECT p.*, "
            "(SELECT COUNT(*) FROM tasks t WHERE t.project_id = p.id) AS task_count, "
            "(SELECT COUNT(*) FROM tasks t WHERE t.project_id = p.id AND t.status NOT IN "
            "('completed','failed','cancelled')) AS active_task_count "
            "FROM projects p WHERE p.user_id = ? ORDER BY p.created_at DESC",
            (user_id,),
        )
        return [dict(r) for r in rows]

    def get_project(self, user_id: str, project_id: str) -> dict | None:
        row = self.db.query_one(
            "SELECT p.*, "
            "(SELECT COUNT(*) FROM tasks t WHERE t.project_id = p.id) AS task_count, "
            "(SELECT COUNT(*) FROM tasks t WHERE t.project_id = p.id AND t.status NOT IN "
            "('completed','failed','cancelled')) AS active_task_count "
            "FROM projects p WHERE p.id = ? AND p.user_id = ?",
            (project_id, user_id),
        )
        return dict(row) if row else None

    def update_project(self, user_id: str, project_id: str, fields: dict[str, Any]) -> dict | None:
        allowed = {"name", "description"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return self.get_project(user_id, project_id)
        updates["updated_at"] = utcnow_iso()
        sets = ", ".join(f"{k} = ?" for k in updates)
        with self.db.transaction() as conn:
            conn.execute(
                f"UPDATE projects SET {sets} WHERE id = ? AND user_id = ?",
                (*updates.values(), project_id, user_id),
            )
        return self.get_project(user_id, project_id)

    def delete_project(self, user_id: str, project_id: str) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute(
                "DELETE FROM projects WHERE id = ? AND user_id = ?", (project_id, user_id)
            )
            return cur.rowcount > 0

    # -------------------------------------------------------------------- tasks
    def create_task(
        self,
        user_id: str,
        objective: str,
        project_id: str | None = None,
        execution_mode: str = "autonomous",
        *,
        source_schedule_id: str | None = None,
        timezone: str | None = None,
    ) -> dict:
        tid = new_id("tsk")
        now = utcnow_iso()
        payload: dict[str, Any] = {
            "task_id": tid,
            "objective": objective,
            "execution_mode": execution_mode,
            "status": "queued",
        }
        if project_id:
            payload["project_id"] = project_id
        if source_schedule_id:
            payload["schedule_id"] = source_schedule_id
        if timezone:
            payload["timezone"] = timezone
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO tasks(id,user_id,project_id,objective,status,execution_mode,timezone,created_at,updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (tid, user_id, project_id, objective, "queued", execution_mode, timezone, now, now),
            )
            self._insert_event(conn, tid, "task.created", payload, now)
        return self.get_task_for_user(user_id, tid)  # type: ignore[return-value]

    def list_tasks(
        self,
        user_id: str,
        *,
        status: str | None = None,
        project_id: str | None = None,
        q: str | None = None,
        sort: str = "created_desc",
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[dict], int]:
        where = ["t.user_id = ?"]
        params: list[Any] = [user_id]
        if status:
            where.append("t.status = ?")
            params.append(status)
        if project_id:
            where.append("t.project_id = ?")
            params.append(project_id)
        if q:
            like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            where.append("(t.objective LIKE ? ESCAPE '\\' OR t.result_summary LIKE ? ESCAPE '\\')")
            params.extend([like, like])
        clause = " AND ".join(where)
        order = {
            "created_desc": "t.created_at DESC",
            "created_asc": "t.created_at ASC",
            "updated_desc": "t.updated_at DESC",
            "oldest": "t.created_at ASC",
        }.get(sort, "t.created_at DESC")
        total = self.db.query_one(
            f"SELECT COUNT(*) AS c FROM tasks t WHERE {clause}", tuple(params)
        )["c"]
        rows = self.db.query_all(
            "SELECT t.*, "
            "(SELECT COUNT(*) FROM task_steps s WHERE s.task_id = t.id) AS step_count, "
            "(SELECT COUNT(*) FROM task_steps s WHERE s.task_id = t.id AND s.status = 'completed') AS completed_steps, "
            "(SELECT COUNT(*) FROM artifacts a WHERE a.task_id = t.id) AS artifact_count, "
            "(SELECT COUNT(*) FROM approvals ap WHERE ap.task_id = t.id AND ap.status = 'pending') AS pending_approvals, "
            "p.name AS project_name "
            "FROM tasks t LEFT JOIN projects p ON p.id = t.project_id "
            f"WHERE {clause} ORDER BY {order} LIMIT ? OFFSET ?",
            tuple(params) + (limit, offset),
        )
        return [_task(r) for r in rows], int(total)  # type: ignore[misc]

    def get_task_for_user(self, user_id: str, task_id: str) -> dict | None:
        row = self.db.query_one(
            "SELECT t.*, p.name AS project_name, "
            "(SELECT COUNT(*) FROM task_steps s WHERE s.task_id = t.id) AS step_count, "
            "(SELECT COUNT(*) FROM task_steps s WHERE s.task_id = t.id AND s.status = 'completed') AS completed_steps, "
            "(SELECT COUNT(*) FROM artifacts a WHERE a.task_id = t.id) AS artifact_count, "
            "(SELECT COUNT(*) FROM approvals ap WHERE ap.task_id = t.id AND ap.status = 'pending') AS pending_approvals "
            "FROM tasks t LEFT JOIN projects p ON p.id = t.project_id "
            "WHERE t.id = ? AND t.user_id = ?",
            (task_id, user_id),
        )
        return _task(row)

    def get_task(self, task_id: str) -> dict | None:
        row = self.db.query_one("SELECT * FROM tasks WHERE id = ?", (task_id,))
        return _task(row)

    def update_task(self, task_id: str, fields: dict[str, Any]) -> dict | None:
        allowed = {
            "status",
            "interpreted_json",
            "memory_context_json",
            "plan_json",
            "result_summary",
            "error_code",
            "error_message",
            "cancel_requested",
            "started_at",
            "completed_at",
            "execution_mode",
            "project_id",
        }
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return self.get_task(task_id)
        updates["updated_at"] = utcnow_iso()
        sets = ", ".join(f"{k} = ?" for k in updates)
        with self.db.transaction() as conn:
            conn.execute(
                f"UPDATE tasks SET {sets} WHERE id = ?", (*updates.values(), task_id)
            )
        return self.get_task(task_id)

    def claim_task(
        self, task_id: str, allowed_statuses: Iterable[str], new_status: str, **fields: Any
    ) -> dict | None:
        """Atomically move a task into a worker-owned status."""
        allowed = set(allowed_statuses)
        with self.db.transaction() as conn:
            row = conn.execute("SELECT status FROM tasks WHERE id = ?", (task_id,)).fetchone()
            if row is None or row["status"] not in allowed:
                return None
            now = utcnow_iso()
            updates: dict[str, Any] = {"status": new_status, "updated_at": now}
            updates.update({k: v for k, v in fields.items() if v is not None})
            sets = ", ".join(f"{k} = ?" for k in updates)
            conn.execute(f"UPDATE tasks SET {sets} WHERE id = ?", (*updates.values(), task_id))
        return self.get_task(task_id)

    def list_runnable_task_ids(self, limit: int = 20) -> list[str]:
        rows = self.db.query_all(
            "SELECT id FROM tasks WHERE status IN ('queued','running','retrying') "
            "AND cancel_requested = 0 ORDER BY created_at ASC LIMIT ?",
            (limit,),
        )
        return [r["id"] for r in rows]

    def list_tasks_by_status(self, statuses: Iterable[str]) -> list[dict]:
        st = list(statuses)
        if not st:
            return []
        marks = ",".join("?" for _ in st)
        rows = self.db.query_all(
            f"SELECT * FROM tasks WHERE status IN ({marks}) ORDER BY created_at ASC", tuple(st)
        )
        return [_task(r) for r in rows]  # type: ignore[misc]

    def task_counts(self, user_id: str) -> dict[str, int]:
        rows = self.db.query_all(
            "SELECT status, COUNT(*) AS c FROM tasks WHERE user_id = ? GROUP BY status", (user_id,)
        )
        return {r["status"]: int(r["c"]) for r in rows}

    def cancel_task(self, user_id: str, task_id: str) -> tuple[dict | None, str]:
        """Cancel a task atomically. Returns (task, outcome)."""
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id)
            ).fetchone()
            if row is None:
                return None, "not_found"
            current = row["status"]
            if current == "cancelled":
                return self._task_from_conn(conn, task_id), "already_cancelled"
            if current in TERMINAL_TASK_STATUSES:
                return self._task_from_conn(conn, task_id), "terminal"
            now = utcnow_iso()
            conn.execute(
                "UPDATE tasks SET status = 'cancelled', cancel_requested = 1, completed_at = ?, updated_at = ? "
                "WHERE id = ?",
                (now, now, task_id),
            )
            conn.execute(
                "UPDATE task_steps SET status = 'cancelled', completed_at = COALESCE(completed_at, ?), "
                "updated_at = ? WHERE task_id = ? AND status IN ('pending','retrying','awaiting_approval')",
                (now, now, task_id),
            )
            conn.execute(
                "UPDATE approvals SET status = 'cancelled', resolved_at = ? "
                "WHERE task_id = ? AND status = 'pending'",
                (now, task_id),
            )
            self._insert_event(
                conn,
                task_id,
                "task.cancelled",
                {"task_id": task_id, "reason": "Cancelled by user"},
                now,
            )
        return self.get_task_for_user(user_id, task_id), "cancelled"

    def _task_from_conn(self, conn: sqlite3.Connection, task_id: str) -> dict | None:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return _task(row)

    # -------------------------------------------------------------------- steps
    def create_steps(self, task_id: str, steps: list[dict]) -> list[dict]:
        now = utcnow_iso()
        with self.db.transaction() as conn:
            for idx, s in enumerate(steps, start=1):
                sid = new_id("stp")
                conn.execute(
                    "INSERT INTO task_steps(id,task_id,step_key,sequence,description,tool_name,arguments_json,"
                    "risk,depends_on_json,expected_output,timeout_seconds,max_attempts,status,idempotency_key,"
                    "created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        sid,
                        task_id,
                        s["id"],
                        idx,
                        s["description"],
                        s["tool"],
                        json_dumps(s.get("arguments", {})),
                        s.get("risk", "read"),
                        json_dumps(s.get("depends_on", [])),
                        s.get("expected_output"),
                        int(s.get("timeout_seconds", 120)),
                        int(s.get("max_attempts", 2)),
                        "pending",
                        f"{task_id}:{s['id']}",
                        now,
                        now,
                    ),
                )
        return self.list_steps(task_id)

    def list_steps(self, task_id: str) -> list[dict]:
        rows = self.db.query_all(
            "SELECT * FROM task_steps WHERE task_id = ? ORDER BY sequence ASC", (task_id,)
        )
        return [_step(r) for r in rows]  # type: ignore[misc]

    def get_step(self, step_id: str) -> dict | None:
        row = self.db.query_one("SELECT * FROM task_steps WHERE id = ?", (step_id,))
        return _step(row)

    def save_plan(
        self,
        task_id: str,
        *,
        interpreted: dict[str, Any],
        memory_context: dict[str, Any],
        plan: dict[str, Any],
        steps: list[dict[str, Any]],
    ) -> bool:
        """Atomically persist plan + steps only while the task is still planning."""
        now = utcnow_iso()
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT status, cancel_requested FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            if row is None or row["status"] != "planning" or row["cancel_requested"]:
                return False
            for idx, s in enumerate(steps, start=1):
                sid = new_id("stp")
                conn.execute(
                    "INSERT INTO task_steps(id,task_id,step_key,sequence,description,tool_name,arguments_json,"
                    "risk,depends_on_json,expected_output,timeout_seconds,max_attempts,status,idempotency_key,"
                    "created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        sid,
                        task_id,
                        s["id"],
                        idx,
                        s["description"],
                        s["tool"],
                        json_dumps(s.get("arguments", {})),
                        s.get("risk", "read"),
                        json_dumps(s.get("depends_on", [])),
                        s.get("expected_output"),
                        int(s.get("timeout_seconds", 120)),
                        int(s.get("max_attempts", 2)),
                        "pending",
                        f"{task_id}:{s['id']}",
                        now,
                        now,
                    ),
                )
            conn.execute(
                "UPDATE tasks SET interpreted_json = ?, memory_context_json = ?, plan_json = ?, updated_at = ? "
                "WHERE id = ?",
                (json_dumps(interpreted), json_dumps(memory_context), json_dumps(plan), now, task_id),
            )
        return True

    def get_step_by_key(self, task_id: str, step_key: str) -> dict | None:
        row = self.db.query_one(
            "SELECT * FROM task_steps WHERE task_id = ? AND step_key = ?", (task_id, step_key)
        )
        return _step(row)

    def update_step(self, step_id: str, fields: dict[str, Any]) -> dict | None:
        allowed = {
            "status",
            "attempt_count",
            "in_flight",
            "result_json",
            "error_code",
            "error_message",
            "started_at",
            "completed_at",
            "description",
            "arguments_json",
            "risk",
            "depends_on_json",
            "expected_output",
            "timeout_seconds",
            "max_attempts",
            "idempotency_key",
        }
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return self.get_step(step_id)
        updates["updated_at"] = utcnow_iso()
        sets = ", ".join(f"{k} = ?" for k in updates)
        with self.db.transaction() as conn:
            conn.execute(f"UPDATE task_steps SET {sets} WHERE id = ?", (*updates.values(), step_id))
        return self.get_step(step_id)

    def claim_step(self, task_id: str, step_id: str, allowed_step_statuses: Iterable[str]) -> dict | None:
        """Atomically start a step only if the task is still active and not cancelled."""
        allowed = set(allowed_step_statuses)
        with self.db.transaction() as conn:
            t = conn.execute(
                "SELECT status, cancel_requested FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            if t is None or t["cancel_requested"] or t["status"] not in ("running", "retrying"):
                return None
            row = conn.execute(
                "SELECT * FROM task_steps WHERE id = ? AND task_id = ?", (step_id, task_id)
            ).fetchone()
            if row is None or row["status"] not in allowed:
                return None
            attempt = int(row["attempt_count"]) + 1
            if attempt > int(row["max_attempts"]):
                return None
            now = utcnow_iso()
            conn.execute(
                "UPDATE task_steps SET status = 'running', attempt_count = ?, in_flight = 1, "
                "started_at = ?, completed_at = NULL, error_code = NULL, error_message = NULL, "
                "updated_at = ? WHERE id = ?",
                (attempt, now, now, step_id),
            )
            new_row = conn.execute("SELECT * FROM task_steps WHERE id = ?", (step_id,)).fetchone()
            return _step(new_row)

    # ------------------------------------------------------------------- events
    def _insert_event(
        self,
        conn: sqlite3.Connection,
        task_id: str,
        event_type: str,
        payload: dict[str, Any],
        created_at: str | None = None,
    ) -> dict:
        eid = new_id("evt")
        now = created_at or utcnow_iso()
        cur = conn.execute(
            "INSERT INTO task_events(id,task_id,event_type,payload_json,created_at) VALUES (?,?,?,?,?)",
            (eid, task_id, event_type, json_dumps(payload), now),
        )
        seq = cur.lastrowid or 0
        return {
            "seq": int(seq),
            "id": eid,
            "task_id": task_id,
            "event_type": event_type,
            "payload": payload,
            "created_at": now,
        }

    def add_event(self, task_id: str, event_type: str, payload: dict[str, Any]) -> dict:
        with self.db.transaction() as conn:
            return self._insert_event(conn, task_id, event_type, payload)

    def list_events(self, task_id: str, after: int = 0, limit: int = 500) -> list[dict]:
        rows = self.db.query_all(
            "SELECT rowid AS seq, * FROM task_events WHERE task_id = ? AND rowid > ? "
            "ORDER BY rowid ASC LIMIT ?",
            (task_id, after, limit),
        )
        return [_event(r) for r in rows]

    def latest_event_seq(self, task_id: str) -> int:
        row = self.db.query_one(
            "SELECT COALESCE(MAX(rowid), 0) AS seq FROM task_events WHERE task_id = ?", (task_id,)
        )
        return int(row["seq"]) if row else 0

    def list_recent_activity(self, user_id: str, limit: int = 12) -> list[dict]:
        rows = self.db.query_all(
            "SELECT e.rowid AS seq, e.*, t.objective AS task_objective "
            "FROM task_events e JOIN tasks t ON t.id = e.task_id "
            "WHERE t.user_id = ? ORDER BY e.rowid DESC LIMIT ?",
            (user_id, limit),
        )
        out: list[dict] = []
        for r in rows:
            ev = _event(r)
            ev["task_objective"] = r["task_objective"]
            out.append(ev)
        return out

    # ---------------------------------------------------------------- approvals
    def create_approval(
        self, task_id: str, step_id: str | None, action_summary: str, action_hash: str, target: str | None
    ) -> dict:
        aid = new_id("apr")
        now = utcnow_iso()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO approvals(id,task_id,step_id,action_summary,action_hash,target,status,created_at) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (aid, task_id, step_id, action_summary, action_hash, target, "pending", now),
            )
        return self.get_approval(aid)  # type: ignore[return-value]

    def get_approval(self, approval_id: str) -> dict | None:
        row = self.db.query_one("SELECT * FROM approvals WHERE id = ?", (approval_id,))
        return dict(row) if row else None

    def list_approvals(self, task_id: str) -> list[dict]:
        rows = self.db.query_all(
            "SELECT * FROM approvals WHERE task_id = ? ORDER BY created_at ASC, rowid ASC", (task_id,)
        )
        return [dict(r) for r in rows]

    def get_pending_approval(self, task_id: str, step_id: str | None = None) -> dict | None:
        if step_id:
            row = self.db.query_one(
                "SELECT * FROM approvals WHERE task_id = ? AND step_id = ? AND status = 'pending' "
                "ORDER BY created_at DESC LIMIT 1",
                (task_id, step_id),
            )
        else:
            row = self.db.query_one(
                "SELECT * FROM approvals WHERE task_id = ? AND status = 'pending' "
                "ORDER BY created_at DESC LIMIT 1",
                (task_id,),
            )
        return dict(row) if row else None

    def latest_approval_for_step(self, step_id: str) -> dict | None:
        row = self.db.query_one(
            "SELECT * FROM approvals WHERE step_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
            (step_id,),
        )
        return dict(row) if row else None

    def resolve_approval(self, approval_id: str, status: str) -> dict | None:
        now = utcnow_iso()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE approvals SET status = ?, resolved_at = ? WHERE id = ? AND status = 'pending'",
                (status, now, approval_id),
            )
        return self.get_approval(approval_id)

    # ---------------------------------------------------------------- artifacts
    def create_artifact(
        self,
        user_id: str,
        task_id: str,
        filename: str,
        title: str | None,
        mime_type: str,
        storage_path: str,
        size_bytes: int,
    ) -> dict:
        aid = new_id("art")
        now = utcnow_iso()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO artifacts(id,user_id,task_id,filename,title,mime_type,storage_path,size_bytes,created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (aid, user_id, task_id, filename, title, mime_type, storage_path, size_bytes, now),
            )
        return self.get_artifact_internal(aid)  # type: ignore[return-value]

    def get_artifact_internal(self, artifact_id: str) -> dict | None:
        row = self.db.query_one(
            "SELECT a.*, t.objective AS task_objective FROM artifacts a JOIN tasks t ON t.id = a.task_id "
            "WHERE a.id = ?",
            (artifact_id,),
        )
        return dict(row) if row else None

    def get_artifact(self, user_id: str, artifact_id: str) -> dict | None:
        row = self.db.query_one(
            "SELECT a.*, t.objective AS task_objective FROM artifacts a JOIN tasks t ON t.id = a.task_id "
            "WHERE a.id = ? AND a.user_id = ?",
            (artifact_id, user_id),
        )
        return dict(row) if row else None

    def list_artifacts(
        self, user_id: str, *, task_id: str | None = None, limit: int = 100
    ) -> list[dict]:
        if task_id:
            rows = self.db.query_all(
                "SELECT a.*, t.objective AS task_objective FROM artifacts a JOIN tasks t ON t.id = a.task_id "
                "WHERE a.user_id = ? AND a.task_id = ? ORDER BY a.created_at DESC",
                (user_id, task_id),
            )
        else:
            rows = self.db.query_all(
                "SELECT a.*, t.objective AS task_objective FROM artifacts a JOIN tasks t ON t.id = a.task_id "
                "WHERE a.user_id = ? ORDER BY a.created_at DESC LIMIT ?",
                (user_id, limit),
            )
        return [dict(r) for r in rows]

    # ----------------------------------------------------------------- memories
    def create_memory(
        self,
        user_id: str,
        memory_type: str,
        content: str,
        *,
        project_id: str | None = None,
        source_task_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        expires_at: str | None = None,
        dedupe: bool = True,
    ) -> dict:
        if project_id:
            proj = self.db.query_one(
                "SELECT id FROM projects WHERE id = ? AND user_id = ?", (project_id, user_id)
            )
            if not proj:
                raise OrbitError(ErrorCode.NOT_FOUND, "Project not found.")
        if memory_type == "long_term" and contains_secret(content):
            raise OrbitError(
                ErrorCode.VALIDATION_ERROR,
                "Credentials and secrets cannot be stored in memory.",
            )
        if dedupe:
            existing = self.db.query_one(
                "SELECT id FROM memories WHERE user_id = ? AND memory_type = ? AND content = ? "
                "AND COALESCE(project_id,'') = COALESCE(?,'') LIMIT 1",
                (user_id, memory_type, content, project_id),
            )
            if existing:
                return self.get_memory(user_id, existing["id"])  # type: ignore[return-value]
        mid = new_id("mem")
        now = utcnow_iso()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO memories(id,user_id,project_id,memory_type,content,source_task_id,metadata_json,"
                "created_at,updated_at,expires_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    mid,
                    user_id,
                    project_id,
                    memory_type,
                    content,
                    source_task_id,
                    json_dumps(metadata) if metadata else None,
                    now,
                    now,
                    expires_at,
                ),
            )
            conn.execute(
                "INSERT INTO memories_fts(memory_id, content) VALUES (?, ?)", (mid, content)
            )
        return self.get_memory(user_id, mid)  # type: ignore[return-value]

    def _memory_query(self, user_id: str, memory_type: str | None, project_id: str | None, q: str | None):
        where = ["m.user_id = ?"]
        params: list[Any] = [user_id]
        if memory_type:
            where.append("m.memory_type = ?")
            params.append(memory_type)
        if project_id:
            where.append("m.project_id = ?")
            params.append(project_id)
        fts_ids: list[str] = []
        if q and q.strip():
            tokens = _fts_tokens(q)
            if tokens:
                fts_query = " OR ".join(f'"{t}"*' for t in tokens)
                try:
                    frows = self.db.query_all(
                        "SELECT memory_id FROM memories_fts WHERE memories_fts MATCH ? LIMIT 200",
                        (fts_query,),
                    )
                    fts_ids = [r["memory_id"] for r in frows]
                except OrbitError:
                    fts_ids = []
            like = "%" + q.strip().replace("%", "\\%").replace("_", "\\_") + "%"
            if fts_ids:
                marks = ",".join("?" for _ in fts_ids)
                where.append(f"(m.id IN ({marks}) OR m.content LIKE ? ESCAPE '\\')")
                params.extend(fts_ids)
                params.append(like)
            else:
                where.append("m.content LIKE ? ESCAPE '\\'")
                params.append(like)
        return " AND ".join(where), tuple(params)

    def list_memories(
        self,
        user_id: str,
        *,
        q: str | None = None,
        memory_type: str | None = None,
        project_id: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        clause, params = self._memory_query(user_id, memory_type, project_id, q)
        rows = self.db.query_all(
            "SELECT m.*, p.name AS project_name, t.objective AS source_task_objective "
            "FROM memories m LEFT JOIN projects p ON p.id = m.project_id "
            "LEFT JOIN tasks t ON t.id = m.source_task_id "
            f"WHERE {clause} ORDER BY m.created_at DESC LIMIT ?",
            params + (limit,),
        )
        return [_memory(r) for r in rows]  # type: ignore[misc]

    def get_memory(self, user_id: str, memory_id: str) -> dict | None:
        row = self.db.query_one(
            "SELECT m.*, p.name AS project_name, t.objective AS source_task_objective "
            "FROM memories m LEFT JOIN projects p ON p.id = m.project_id "
            "LEFT JOIN tasks t ON t.id = m.source_task_id "
            "WHERE m.id = ? AND m.user_id = ?",
            (memory_id, user_id),
        )
        return _memory(row)

    def delete_memory(self, user_id: str, memory_id: str) -> bool:
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT id FROM memories WHERE id = ? AND user_id = ?", (memory_id, user_id)
            ).fetchone()
            if not row:
                return False
            conn.execute("DELETE FROM memories_fts WHERE memory_id = ?", (memory_id,))
            conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        return True

    def memory_candidates(
        self,
        user_id: str,
        *,
        project_id: str | None,
        include_types: tuple[str, ...] = ("long_term", "episodic"),
        limit: int = 150,
    ) -> list[dict]:
        """Scoped candidate memories: never exposes unrelated projects."""
        marks = ",".join("?" for _ in include_types)
        if project_id:
            rows = self.db.query_all(
                f"SELECT * FROM memories WHERE user_id = ? AND memory_type IN ({marks}) "
                "AND (project_id = ? OR project_id IS NULL) AND (expires_at IS NULL OR expires_at > ?) "
                "ORDER BY created_at DESC LIMIT ?",
                (user_id, *include_types, project_id, utcnow_iso(), limit),
            )
        else:
            rows = self.db.query_all(
                f"SELECT * FROM memories WHERE user_id = ? AND memory_type IN ({marks}) "
                "AND project_id IS NULL AND (expires_at IS NULL OR expires_at > ?) "
                "ORDER BY created_at DESC LIMIT ?",
                (user_id, *include_types, utcnow_iso(), limit),
            )
        return [_memory(r) for r in rows]  # type: ignore[misc]

    def delete_expired_working_memory(self) -> int:
        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT id FROM memories WHERE memory_type = 'working' AND expires_at IS NOT NULL AND expires_at < ?",
                (utcnow_iso(),),
            ).fetchall()
            for r in rows:
                conn.execute("DELETE FROM memories_fts WHERE memory_id = ?", (r["id"],))
                conn.execute("DELETE FROM memories WHERE id = ?", (r["id"],))
            return len(rows)

    # ---------------------------------------------------------------- schedules
    def create_schedule(
        self,
        user_id: str,
        name: str | None,
        template: dict[str, Any],
        expression: str,
        timezone: str,
        kind: str,
        next_run_at: str | None,
        *,
        automation_name: str | None = None,
        automation_status: str = "not_configured",
        automation_detail: str | None = None,
    ) -> dict:
        sid = new_id("sch")
        now = utcnow_iso()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO schedules(id,user_id,name,task_template_json,schedule_expression,timezone,"
                "enabled,next_run_at,created_at,updated_at,automation_name,automation_status,automation_detail,kind) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    sid,
                    user_id,
                    name,
                    json_dumps(template),
                    expression,
                    timezone,
                    1,
                    next_run_at,
                    now,
                    now,
                    automation_name,
                    automation_status,
                    automation_detail,
                    kind,
                ),
            )
        return self.get_schedule_internal(sid)  # type: ignore[return-value]

    def list_schedules(self, user_id: str) -> list[dict]:
        rows = self.db.query_all(
            "SELECT s.*, p.name AS project_name, "
            "(SELECT sr.task_id FROM schedule_runs sr WHERE sr.schedule_id = s.id "
            " ORDER BY sr.created_at DESC, sr.rowid DESC LIMIT 1) AS last_task_id "
            "FROM schedules s LEFT JOIN projects p ON p.id = json_extract(s.task_template_json, '$.project_id') "
            "WHERE s.user_id = ? ORDER BY s.created_at DESC",
            (user_id,),
        )
        return [_schedule(r) for r in rows]  # type: ignore[misc]

    def get_schedule(self, user_id: str, schedule_id: str) -> dict | None:
        row = self.db.query_one(
            "SELECT s.*, "
            "(SELECT sr.task_id FROM schedule_runs sr WHERE sr.schedule_id = s.id "
            " ORDER BY sr.created_at DESC, sr.rowid DESC LIMIT 1) AS last_task_id "
            "FROM schedules s WHERE s.id = ? AND s.user_id = ?",
            (schedule_id, user_id),
        )
        return _schedule(row)

    def get_schedule_internal(self, schedule_id: str) -> dict | None:
        row = self.db.query_one(
            "SELECT s.*, "
            "(SELECT sr.task_id FROM schedule_runs sr WHERE sr.schedule_id = s.id "
            " ORDER BY sr.created_at DESC, sr.rowid DESC LIMIT 1) AS last_task_id "
            "FROM schedules s WHERE s.id = ?",
            (schedule_id,),
        )
        return _schedule(row)

    def update_schedule(self, schedule_id: str, fields: dict[str, Any]) -> dict | None:
        allowed = {
            "name",
            "task_template_json",
            "schedule_expression",
            "timezone",
            "enabled",
            "next_run_at",
            "last_run_at",
            "automation_name",
            "automation_status",
            "automation_detail",
            "kind",
        }
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return self.get_schedule_internal(schedule_id)
        updates["updated_at"] = utcnow_iso()
        sets = ", ".join(f"{k} = ?" for k in updates)
        with self.db.transaction() as conn:
            conn.execute(
                f"UPDATE schedules SET {sets} WHERE id = ?", (*updates.values(), schedule_id)
            )
        return self.get_schedule_internal(schedule_id)

    def delete_schedule(self, user_id: str, schedule_id: str) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute(
                "DELETE FROM schedules WHERE id = ? AND user_id = ?", (schedule_id, user_id)
            )
            return cur.rowcount > 0

    def due_schedules(self, now_iso: str | None = None, limit: int = 20) -> list[dict]:
        rows = self.db.query_all(
            "SELECT * FROM schedules WHERE enabled = 1 AND next_run_at IS NOT NULL "
            "AND next_run_at <= ? ORDER BY next_run_at ASC LIMIT ?",
            (now_iso or utcnow_iso(), limit),
        )
        return [_schedule(r) for r in rows]  # type: ignore[misc]

    def claim_schedule_slot(
        self,
        schedule_id: str,
        expected_next_run_at: str | None,
        new_next_run_at: str | None,
        *,
        disable: bool = False,
    ) -> dict | None:
        """Atomically advance a schedule slot; returns None if already claimed."""
        now = utcnow_iso()
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM schedules WHERE id = ?", (schedule_id,)
            ).fetchone()
            if row is None or not row["enabled"]:
                return None
            if row["next_run_at"] != expected_next_run_at:
                return None
            conn.execute(
                "UPDATE schedules SET next_run_at = ?, last_run_at = ?, enabled = ?, updated_at = ? "
                "WHERE id = ?",
                (new_next_run_at, now, 0 if disable else 1, now, schedule_id),
            )
        return self.get_schedule_internal(schedule_id)

    def record_schedule_run(
        self, schedule_id: str, task_id: str | None, triggered_by: str, scheduled_for: str | None
    ) -> dict:
        rid = new_id("srn")
        now = utcnow_iso()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO schedule_runs(id,schedule_id,task_id,triggered_by,scheduled_for,created_at) "
                "VALUES (?,?,?,?,?,?)",
                (rid, schedule_id, task_id, triggered_by, scheduled_for, now),
            )
        return {"id": rid, "schedule_id": schedule_id, "task_id": task_id, "created_at": now}

    def recent_schedule_run(self, schedule_id: str, since_iso: str) -> dict | None:
        row = self.db.query_one(
            "SELECT * FROM schedule_runs WHERE schedule_id = ? AND created_at >= ? "
            "ORDER BY created_at DESC LIMIT 1",
            (schedule_id, since_iso),
        )
        return dict(row) if row else None

    def list_schedule_runs(self, schedule_id: str, limit: int = 20) -> list[dict]:
        rows = self.db.query_all(
            "SELECT sr.*, t.status AS task_status FROM schedule_runs sr "
            "LEFT JOIN tasks t ON t.id = sr.task_id WHERE sr.schedule_id = ? "
            "ORDER BY sr.created_at DESC LIMIT ?",
            (schedule_id, limit),
        )
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------- usage
    def add_usage_record(
        self,
        task_id: str | None,
        user_id: str | None,
        provider: str | None,
        model: str | None,
        input_tokens: int | None,
        output_tokens: int | None,
        estimated_cost: float | None,
    ) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO usage_records(id,task_id,user_id,provider,model,input_tokens,output_tokens,"
                "estimated_cost,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    new_id("usg"),
                    task_id,
                    user_id,
                    provider,
                    model,
                    input_tokens,
                    output_tokens,
                    estimated_cost,
                    utcnow_iso(),
                ),
            )

    def task_usage(self, task_id: str) -> dict[str, float]:
        row = self.db.query_one(
            "SELECT COALESCE(SUM(input_tokens),0) AS input_tokens, "
            "COALESCE(SUM(output_tokens),0) AS output_tokens, "
            "COALESCE(SUM(estimated_cost),0) AS estimated_cost "
            "FROM usage_records WHERE task_id = ?",
            (task_id,),
        )
        return {
            "input_tokens": int(row["input_tokens"]),
            "output_tokens": int(row["output_tokens"]),
            "estimated_cost": float(row["estimated_cost"]),
        }

    # -------------------------------------------------------- connector checks
    def add_connector_check(
        self,
        user_id: str,
        connector_name: str,
        status: str,
        detail: str,
        upstream_status: int | None = None,
    ) -> dict:
        cid = new_id("chk")
        now = utcnow_iso()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO connector_checks(id,user_id,connector_name,status,detail,upstream_status,created_at) "
                "VALUES (?,?,?,?,?,?,?)",
                (cid, user_id, connector_name, status, detail, upstream_status, now),
            )
        return {
            "id": cid,
            "connector_name": connector_name,
            "status": status,
            "detail": detail,
            "upstream_status": upstream_status,
            "created_at": now,
        }

    def latest_connector_checks(self, user_id: str) -> dict[str, dict]:
        rows = self.db.query_all(
            "SELECT * FROM connector_checks WHERE user_id = ? ORDER BY created_at DESC, rowid DESC",
            (user_id,),
        )
        latest: dict[str, dict] = {}
        for r in rows:
            name = r["connector_name"]
            if name not in latest:
                latest[name] = dict(r)
        return latest
