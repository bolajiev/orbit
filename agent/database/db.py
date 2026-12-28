"""SQLite connection management and controlled migrations."""
from __future__ import annotations

import logging
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from ..errors import ErrorCode, OrbitError
from ..utils import utcnow

log = logging.getLogger("orbit.database")

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


class Database:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(
            str(self.path),
            timeout=30.0,
            check_same_thread=False,
            isolation_level=None,
        )
        self._conn.row_factory = sqlite3.Row
        self._configure()
        self._migrate()

    def _configure(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA foreign_keys = ON")
            cur.execute("PRAGMA journal_mode = WAL")
            cur.execute("PRAGMA synchronous = NORMAL")
            cur.execute("PRAGMA busy_timeout = 30000")

    def _migrate(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
            )
            applied = {
                int(r["version"])
                for r in cur.execute("SELECT version FROM schema_migrations").fetchall()
            }
            files = sorted(MIGRATIONS_DIR.glob("*.sql"))
            pending: list[tuple[int, Path]] = []
            for f in files:
                try:
                    version = int(f.name.split("_", 1)[0])
                except ValueError:
                    continue
                if version not in applied:
                    pending.append((version, f))
            if not pending:
                return
            # Back up before applying schema changes to an existing populated DB.
            has_tables = cur.execute(
                "SELECT COUNT(*) AS c FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' AND name != 'schema_migrations'"
            ).fetchone()["c"]
            if has_tables and (self.path.exists() and self.path.stat().st_size > 0):
                backup = self.path.with_suffix(
                    self.path.suffix + f".bak-{utcnow().strftime('%Y%m%d%H%M%S')}"
                )
                try:
                    self._backup_locked(backup)
                    log.info("Database backup written before migration: %s", backup.name)
                except Exception as exc:  # pragma: no cover - defensive
                    log.warning("Could not create migration backup: %s", type(exc).__name__)
            for version, file in pending:
                sql = file.read_text(encoding="utf-8")
                applied_at = utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
                script = (
                    "BEGIN IMMEDIATE;\n"
                    + sql
                    + "\nINSERT INTO schema_migrations(version, name, applied_at) VALUES ("
                    + str(version)
                    + ", '"
                    + file.name.replace("'", "''")
                    + "', '"
                    + applied_at
                    + "');\nCOMMIT;\n"
                )
                try:
                    cur.executescript(script)
                except Exception as exc:
                    try:
                        if self._conn.in_transaction:
                            self._conn.execute("ROLLBACK")
                    except sqlite3.Error:
                        pass
                    log.error("Migration %s failed: %s", file.name, type(exc).__name__)
                    raise OrbitError(
                        ErrorCode.DATABASE_ERROR,
                        "Database migration failed.",
                        status_code=500,
                    ) from exc

    def _backup_locked(self, destination: Path) -> None:
        dest = sqlite3.connect(str(destination))
        try:
            self._conn.backup(dest)
        finally:
            dest.close()

    def backup(self, destination: Path) -> None:
        with self._lock:
            self._backup_locked(destination)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
                self._conn.execute("COMMIT")
            except Exception:
                try:
                    self._conn.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise

    def execute(self, sql: str, params: tuple[Any, ...] | dict[str, Any] = ()) -> sqlite3.Cursor:
        with self._lock:
            try:
                return self._conn.execute(sql, params)
            except sqlite3.Error as exc:
                log.error("Database execute failed: %s", type(exc).__name__)
                raise OrbitError(
                    ErrorCode.DATABASE_ERROR, "A storage error occurred.", status_code=500
                ) from exc

    def query_one(
        self, sql: str, params: tuple[Any, ...] | dict[str, Any] = ()
    ) -> sqlite3.Row | None:
        with self._lock:
            return self._conn.execute(sql, params).fetchone()

    def query_all(
        self, sql: str, params: tuple[Any, ...] | dict[str, Any] = ()
    ) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except sqlite3.Error:
                pass
