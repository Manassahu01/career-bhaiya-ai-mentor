"""Authentication (PBKDF2-HMAC-SHA256) and user-scoped SQLite workspace service."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from app.core.exceptions import CareerAssistantError
from app.db.database import WorkspaceDatabase
from app.schemas.workspace import (
    AuthUserSummary,
    RoadmapTaskPayload,
    SavedInsightPayload,
    WorkspaceConversationMessage,
    WorkspaceConversationPayload,
    WorkspaceProfilePayload,
)

PBKDF2_ITERATIONS = 200_000
SESSION_TTL_DAYS = 14
AUTH_COOKIE_NAME = "cb_session"


def _hash_password(password: str, salt_hex: str | None = None) -> str:
    salt = salt_hex or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${digest}"


def _verify_password(password: str, encoded: str) -> bool:
    parts = str(encoded or "").split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    _, iter_str, salt, expected_hex = parts
    try:
        iters = int(iter_str)
    except ValueError:
        return False
    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iters,
    ).hex()
    return hmac.compare_digest(candidate, expected_hex)


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class WorkspaceService:
    """User-scoped workspace persistence & session authentication over SQLite."""

    def __init__(self, db: WorkspaceDatabase):
        self.db = db

    def register_user(self, *, email: str, password: str, display_name: str = "") -> tuple[AuthUserSummary, str]:
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        clean_name = display_name.strip() or email.split("@", 1)[0][:40]
        user_id = f"usr_{secrets.token_hex(8)}"
        pw_hash = _hash_password(password)
        raw_token = f"cbs_{secrets.token_urlsafe(32)}"
        token_hash = _hash_token(raw_token)
        expires_iso = (now + timedelta(days=SESSION_TTL_DAYS)).isoformat()

        with self.db.transaction() as conn:
            existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            if existing is not None:
                raise CareerAssistantError(
                    code="email_already_registered",
                    message="An account with that email address already exists.",
                    status_code=409,
                    stage="validation",
                )
            conn.execute(
                "INSERT INTO users (id, email, display_name, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, email, clean_name, pw_hash, now_iso),
            )
            conn.execute(
                "INSERT INTO workspace_profiles (user_id, updated_at, include_profile_in_chat) VALUES (?, ?, 0)",
                (user_id, now_iso),
            )
            conn.execute(
                "INSERT INTO auth_sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (token_hash, user_id, now_iso, expires_iso),
            )

        return (
            AuthUserSummary(id=user_id, email=email, display_name=clean_name, created_at=now_iso),
            raw_token,
        )

    def login_user(self, *, email: str, password: str) -> tuple[AuthUserSummary, str]:
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        expires_iso = (now + timedelta(days=SESSION_TTL_DAYS)).isoformat()
        raw_token = f"cbs_{secrets.token_urlsafe(32)}"
        token_hash = _hash_token(raw_token)

        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT id, email, display_name, password_hash, created_at FROM users WHERE email = ?",
                (email,),
            ).fetchone()
            if row is None or not _verify_password(password, str(row["password_hash"])):
                raise CareerAssistantError(
                    code="invalid_credentials",
                    message="Invalid email or password.",
                    status_code=401,
                    stage="authentication",
                )
            conn.execute(
                "INSERT INTO auth_sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (token_hash, str(row["id"]), now_iso, expires_iso),
            )

        return (
            AuthUserSummary(
                id=str(row["id"]),
                email=str(row["email"]),
                display_name=str(row["display_name"]),
                created_at=str(row["created_at"]),
            ),
            raw_token,
        )

    def resolve_user_by_token(self, raw_token: str | None) -> AuthUserSummary | None:
        if not raw_token:
            return None
        token_hash = _hash_token(raw_token.strip())
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.db.read() as conn:
            row = conn.execute(
                """
                SELECT u.id, u.email, u.display_name, u.created_at, s.expires_at
                FROM auth_sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
            if row is None or str(row["expires_at"]) <= now_iso:
                return None
            return AuthUserSummary(
                id=str(row["id"]),
                email=str(row["email"]),
                display_name=str(row["display_name"]),
                created_at=str(row["created_at"]),
            )

    def revoke_token(self, raw_token: str | None) -> None:
        if not raw_token:
            return
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (_hash_token(raw_token.strip()),))

    def get_workspace_state(self, user_id: str) -> dict[str, Any]:
        with self.db.read() as conn:
            prof = conn.execute("SELECT * FROM workspace_profiles WHERE user_id = ?", (user_id,)).fetchone()
            profile = WorkspaceProfilePayload(
                education_level=str(prof["education_level"]) if prof else "",
                target_role=str(prof["target_role"]) if prof else "",
                current_skills=str(prof["current_skills"]) if prof else "",
                career_goals=str(prof["career_goals"]) if prof else "",
                preferred_learning_style=str(prof["preferred_learning_style"]) if prof else "",
                include_profile_in_chat=bool(prof["include_profile_in_chat"]) if prof else False,
                selected_role=prof["selected_role"] if prof else "data_analyst",
                theme=str(prof["theme"]) if prof else "system",  # type: ignore[arg-type]
                updated_at=str(prof["updated_at"]) if prof else "",
            )

            tasks_rows = conn.execute(
                "SELECT id, role, source_id, category, milestone, title, status, priority, created_at FROM roadmap_tasks WHERE user_id = ? ORDER BY rowid",
                (user_id,),
            ).fetchall()
            tasks = [
                RoadmapTaskPayload(
                    id=str(r["id"]),
                    role=r["role"],
                    source_id=r["source_id"],
                    category=str(r["category"]),  # type: ignore[arg-type]
                    milestone=str(r["milestone"]),
                    title=str(r["title"]),
                    status=str(r["status"]),  # type: ignore[arg-type]
                    priority=str(r["priority"]),  # type: ignore[arg-type]
                    created_at=str(r["created_at"]),
                )
                for r in tasks_rows
            ]

            res_rows = conn.execute(
                "SELECT resource_id FROM saved_resources WHERE user_id = ? ORDER BY saved_at DESC",
                (user_id,),
            ).fetchall()
            saved_resource_ids = [str(r["resource_id"]) for r in res_rows]

            insight_rows = conn.execute(
                "SELECT id, title, category, summary, item_type, source_path, updated_at FROM saved_insights WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
            saved_insights = [
                SavedInsightPayload(
                    id=str(r["id"]),
                    title=str(r["title"]),
                    category=str(r["category"]),
                    summary=str(r["summary"]),
                    item_type=r["item_type"],
                    source_path=r["source_path"],
                    updated_at=str(r["updated_at"]),
                )
                for r in insight_rows
            ]

            conv_rows = conn.execute(
                "SELECT id, title, session_id, updated_at, messages_json FROM chat_conversations WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
            conversations: list[WorkspaceConversationPayload] = []
            for r in conv_rows:
                try:
                    raw_msgs = json.loads(str(r["messages_json"]))
                    parsed_msgs = []
                    seen = set()
                    for m in raw_msgs:
                        if not isinstance(m, dict):
                            continue
                        stamp = m.get("timestamp", 0)
                        if type(stamp) is not int or not 0 <= stamp <= 253402300799999:
                            m["timestamp"] = 0
                        try:
                            record = WorkspaceConversationMessage.model_validate(m)
                        except ValueError:
                            continue
                        if record.id.strip() and record.id.strip() not in seen:
                            parsed_msgs.append(record)
                            seen.add(record.id.strip())
                except Exception:
                    parsed_msgs = []
                conversations.append(
                    WorkspaceConversationPayload(
                        id=str(r["id"]),
                        title=str(r["title"]),
                        session_id=str(r["session_id"]),
                        updated_at=r["updated_at"] if isinstance(r["updated_at"], int) and 0 <= r["updated_at"] <= 253402300799999 else 0,
                        messages=parsed_msgs,
                    )
                )

        return {
            "authenticated": True,
            "profile": profile.model_dump(),
            "tasks": [t.model_dump() for t in tasks],
            "saved_resource_ids": saved_resource_ids,
            "saved_insights": [i.model_dump() for i in saved_insights],
            "conversations": [c.model_dump() for c in conversations],
        }

    def save_profile(self, user_id: str, payload: WorkspaceProfilePayload) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO workspace_profiles (
                    user_id, education_level, target_role, current_skills, career_goals,
                    preferred_learning_style, include_profile_in_chat, theme, selected_role, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    education_level=excluded.education_level,
                    target_role=excluded.target_role,
                    current_skills=excluded.current_skills,
                    career_goals=excluded.career_goals,
                    preferred_learning_style=excluded.preferred_learning_style,
                    include_profile_in_chat=excluded.include_profile_in_chat,
                    theme=excluded.theme,
                    selected_role=excluded.selected_role,
                    updated_at=excluded.updated_at
                """,
                (
                    user_id,
                    payload.education_level,
                    payload.target_role,
                    payload.current_skills,
                    payload.career_goals,
                    payload.preferred_learning_style,
                    1 if payload.include_profile_in_chat else 0,
                    payload.theme,
                    payload.selected_role,
                    now_iso,
                ),
            )
        return {**payload.model_dump(), "updated_at": now_iso}

    def replace_roadmap(self, user_id: str, tasks: list[RoadmapTaskPayload]) -> list[dict[str, Any]]:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM roadmap_tasks WHERE user_id = ?", (user_id,))
            for task in tasks:
                conn.execute(
                    """
                    INSERT INTO roadmap_tasks (user_id, id, role, source_id, category, milestone, title, status, priority, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        task.id,
                        task.role,
                        task.source_id,
                        task.category,
                        task.milestone,
                        task.title,
                        task.status,
                        task.priority,
                        task.created_at or now_iso,
                    ),
                )
        return [t.model_dump() for t in tasks]

    def replace_saved(
        self,
        user_id: str,
        *,
        resource_ids: list[str],
        insights: list[SavedInsightPayload],
    ) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat()
        deduped_ids = list(dict.fromkeys(r.strip() for r in resource_ids if r.strip()))
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM saved_resources WHERE user_id = ?", (user_id,))
            for rid in deduped_ids:
                conn.execute(
                    "INSERT INTO saved_resources (user_id, resource_id, saved_at) VALUES (?, ?, ?)",
                    (user_id, rid, now_iso),
                )
            conn.execute("DELETE FROM saved_insights WHERE user_id = ?", (user_id,))
            for ins in insights:
                conn.execute(
                    """
                    INSERT INTO saved_insights (user_id, id, title, category, summary, item_type, source_path, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (user_id, ins.id, ins.title, ins.category, ins.summary, ins.item_type, ins.source_path, ins.updated_at or now_iso),
                )
        return {
            "saved_resource_ids": deduped_ids,
            "saved_insights": [i.model_dump() for i in insights],
        }

    def replace_conversations(self, user_id: str, conversations: list[WorkspaceConversationPayload]) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM chat_conversations WHERE user_id = ?", (user_id,))
            for conv in conversations:
                msgs_json = json.dumps([m.model_dump() for m in conv.messages], ensure_ascii=False)
                conn.execute(
                    """
                    INSERT INTO chat_conversations (user_id, id, title, session_id, updated_at, messages_json)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (user_id, conv.id, conv.title, conv.session_id, str(conv.updated_at), msgs_json),
                )
        return [c.model_dump() for c in conversations]

    def clear_user_workspace_data(self, user_id: str) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM roadmap_tasks WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM saved_resources WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM saved_insights WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM chat_conversations WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM placement_snapshots WHERE user_id = ?", (user_id,))
            conn.execute(
                """
                UPDATE workspace_profiles SET
                    education_level='', target_role='', current_skills='', career_goals='',
                    preferred_learning_style='', include_profile_in_chat=0, updated_at=?
                WHERE user_id = ?
                """,
                (now_iso, user_id),
            )

    def delete_user_account(self, user_id: str) -> None:
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
