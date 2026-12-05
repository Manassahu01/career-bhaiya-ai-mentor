"""Lightweight SQLite persistence engine with versioned schema migrations."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

MIGRATIONS: tuple[tuple[int, str, tuple[str, ...]], ...] = (
    (
        1,
        "initial_workspace_schema",
        (
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS auth_sessions (
                token_hash TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL
            )
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_auth_sessions_user ON auth_sessions(user_id)
            """,
            """
            CREATE TABLE IF NOT EXISTS workspace_profiles (
                user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                education_level TEXT NOT NULL DEFAULT '',
                target_role TEXT NOT NULL DEFAULT '',
                current_skills TEXT NOT NULL DEFAULT '',
                career_goals TEXT NOT NULL DEFAULT '',
                preferred_learning_style TEXT NOT NULL DEFAULT '',
                include_profile_in_chat INTEGER NOT NULL DEFAULT 1,
                theme TEXT NOT NULL DEFAULT 'system',
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS roadmap_tasks (
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                id TEXT NOT NULL,
                category TEXT NOT NULL,
                milestone TEXT NOT NULL,
                title TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'not_started',
                priority TEXT NOT NULL DEFAULT 'medium',
                created_at TEXT NOT NULL,
                PRIMARY KEY (user_id, id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS saved_resources (
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                resource_id TEXT NOT NULL,
                saved_at TEXT NOT NULL,
                PRIMARY KEY (user_id, resource_id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS chat_conversations (
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                id TEXT NOT NULL,
                title TEXT NOT NULL,
                session_id TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                messages_json TEXT NOT NULL,
                PRIMARY KEY (user_id, id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS saved_insights (
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                id TEXT NOT NULL,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                summary TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_id, id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS placement_snapshots (
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                placement_probability REAL NOT NULL,
                placement_label TEXT NOT NULL,
                model_variant TEXT NOT NULL,
                cgpa REAL NOT NULL,
                coding_skill REAL NOT NULL,
                internships_count INTEGER NOT NULL,
                projects_count INTEGER NOT NULL,
                PRIMARY KEY (user_id, id)
            )
            """,
        ),
    ),
    (2, "preserve_workspace_item_details", (
        "ALTER TABLE roadmap_tasks ADD COLUMN role TEXT",
        "ALTER TABLE saved_insights ADD COLUMN item_type TEXT NOT NULL DEFAULT 'mentor_reply'",
        "ALTER TABLE saved_insights ADD COLUMN source_path TEXT",
    )),
    (3, "workspace_learning_track_and_guide", (
        "ALTER TABLE workspace_profiles ADD COLUMN selected_role TEXT NOT NULL DEFAULT 'data_analyst'",
        "ALTER TABLE roadmap_tasks ADD COLUMN source_id TEXT",
    )),
)


class WorkspaceDatabase:
    """Thread-safe SQLite database wrapper running idempotent schema migrations."""

    def __init__(self, db_path: Path | str):
        self.db_path = Path(db_path)
        self._use_memory = False
        self._keepalive_conn: sqlite3.Connection | None = None
        try:
            self.apply_migrations()
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode & 0xff not in {sqlite3.SQLITE_READONLY, sqlite3.SQLITE_CANTOPEN}:
                raise
            # Support strictly read-only containers (e.g. `docker run --read-only` without tmpfs)
            self._use_memory = True
            self._keepalive_conn = sqlite3.connect(
                "file:career_bhaiya_memdb?mode=memory&cache=shared",
                uri=True,
                timeout=15.0,
                check_same_thread=False,
            )
            self.apply_migrations()

    @property
    def persistent(self) -> bool:
        return not self._use_memory

    def _connect(self) -> sqlite3.Connection:
        if self._use_memory:
            conn = sqlite3.connect(
                "file:career_bhaiya_memdb?mode=memory&cache=shared",
                uri=True,
                timeout=15.0,
                check_same_thread=False,
            )
        else:
            conn = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    def apply_migrations(self) -> list[int]:
        """Apply any unapplied SQL schema migrations and return applied version numbers."""
        applied_now: list[int] = []
        with self.transaction() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                )
                """
            )
            rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
            existing = {int(row["version"]) for row in rows}
            now_iso = datetime.now(timezone.utc).isoformat()
            for version, name, statements in MIGRATIONS:
                if version in existing:
                    continue
                for stmt in statements:
                    conn.execute(stmt)
                conn.execute(
                    "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                    (version, name, now_iso),
                )
                applied_now.append(version)
        return applied_now

    def current_schema_version(self) -> int:
        with self.read() as conn:
            row = conn.execute("SELECT COALESCE(MAX(version), 0) AS v FROM schema_migrations").fetchone()
            return int(row["v"]) if row else 0
