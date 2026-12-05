"""Session-isolated bounded conversation history store for the AI Student Mentor.

Provides strict isolation between session IDs, sliding TTL expiration, LRU eviction,
and configurable turn truncation. Never stores global shared history across users and
never stores ML prediction data or API keys.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Mapping, Sequence

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from app.core.config import (
    DEFAULT_SESSION_HISTORY_LIMIT,
    DEFAULT_SESSION_TTL_SECONDS,
)
from app.schemas.mentor import ALLOWED_ROLES, MAX_ASSISTANT_HISTORY_LENGTH, MAX_MESSAGE_LENGTH


@dataclass(frozen=True)
class ChatTurn:
    """Validated normalized conversation turn."""

    role: str
    content: str


@dataclass
class _SessionRecord:
    turns: list[ChatTurn]
    updated_at: float


def normalize_turn_role(role: str) -> str:
    cleaned = str(role or "").strip().lower()
    if cleaned not in ALLOWED_ROLES:
        raise ValueError(f"Unsupported message role. Allowed roles: {', '.join(sorted(ALLOWED_ROLES))}.")
    return "model" if cleaned == "assistant" else cleaned


def validate_history_turns(
    history: Sequence[Mapping[str, str] | ChatTurn] | None,
    *,
    max_history_messages: int = DEFAULT_SESSION_HISTORY_LIMIT,
) -> list[ChatTurn]:
    """Validate incoming client history without mutating the caller's collection."""
    turns = list(history or [])
    if len(turns) > max_history_messages:
        raise ValueError(f"Conversation history exceeds maximum of {max_history_messages} messages.")

    validated: list[ChatTurn] = []
    for item in turns:
        if isinstance(item, ChatTurn):
            raw_role, raw_text = item.role, item.content
        elif isinstance(item, Mapping):
            raw_role = item.get("role", "")
            raw_text = item.get("content", "")
        else:
            raise ValueError("Each history item must be an object with 'role' and 'content'.")

        if not isinstance(raw_text, str):
            raise ValueError("History message content must be a string.")
        text = raw_text.strip()
        if not text:
            raise ValueError("History message content must not be empty.")

        norm_role = normalize_turn_role(raw_role)
        if norm_role == "user":
            if len(text) > MAX_MESSAGE_LENGTH:
                raise ValueError(f"History message content exceeds maximum length of {MAX_MESSAGE_LENGTH} characters.")
        else:
            if len(text) > MAX_ASSISTANT_HISTORY_LENGTH:
                raise ValueError(
                    f"History message content exceeds maximum length of {MAX_ASSISTANT_HISTORY_LENGTH} characters."
                )
            if len(text) > MAX_MESSAGE_LENGTH:
                text = text[:MAX_MESSAGE_LENGTH]

        validated.append(ChatTurn(role=norm_role, content=text))
    return validated


def turns_to_langchain_messages(turns: Sequence[ChatTurn]) -> list[BaseMessage]:
    """Convert validated turns into LangChain ``HumanMessage`` / ``AIMessage`` objects."""
    messages: list[BaseMessage] = []
    for turn in turns:
        if turn.role == "user":
            messages.append(HumanMessage(content=turn.content))
        else:
            messages.append(AIMessage(content=turn.content))
    return messages


class SessionHistoryStore:
    """Thread-safe, memory-bounded, session-isolated conversation turn store."""

    def __init__(
        self,
        *,
        max_history_messages: int = DEFAULT_SESSION_HISTORY_LIMIT,
        ttl_seconds: int = DEFAULT_SESSION_TTL_SECONDS,
        max_sessions: int = 512,
        clock_fn=time.monotonic,
    ):
        self.max_history_messages = max(0, int(max_history_messages))
        self.ttl_seconds = max(1, int(ttl_seconds))
        self.max_sessions = max(1, int(max_sessions))
        self._clock_fn = clock_fn
        self._lock = threading.Lock()
        self._sessions: OrderedDict[str, _SessionRecord] = OrderedDict()

    def _evict_expired(self, now: float) -> None:
        expired = [sid for sid, rec in self._sessions.items() if (now - rec.updated_at) > self.ttl_seconds]
        for sid in expired:
            self._sessions.pop(sid, None)

    def get_history(self, session_id: str | None) -> list[ChatTurn]:
        """Return bounded history for ``session_id`` or ``[]`` if missing/expired."""
        if not session_id:
            return []
        now = float(self._clock_fn())
        with self._lock:
            self._evict_expired(now)
            record = self._sessions.get(session_id)
            if record is None:
                return []
            self._sessions.move_to_end(session_id)
            limit = self.max_history_messages
            return list(record.turns[-limit:]) if limit > 0 else []

    def resolve_history(
        self,
        client_history: Sequence[Mapping[str, str] | ChatTurn] | None,
        *,
        session_id: str | None = None,
    ) -> list[ChatTurn]:
        """Validate client history or fall back to session-stored turns safely."""
        validated = validate_history_turns(
            client_history,
            max_history_messages=self.max_history_messages,
        )
        if validated:
            return validated[-self.max_history_messages :] if self.max_history_messages > 0 else []
        return self.get_history(session_id)

    def append_exchange(
        self,
        session_id: str | None,
        *,
        user_message: str,
        assistant_reply: str,
        base_turns: Sequence[ChatTurn] | None = None,
    ) -> None:
        """Persist the latest exchange under ``session_id``, keeping turns bounded."""
        if not session_id or self.max_history_messages <= 0:
            return
        now = float(self._clock_fn())
        safe_reply = assistant_reply[:MAX_MESSAGE_LENGTH] if len(assistant_reply) > MAX_MESSAGE_LENGTH else assistant_reply
        new_turns = [
            *(list(base_turns) if base_turns is not None else self.get_history(session_id)),
            ChatTurn(role="user", content=user_message[:MAX_MESSAGE_LENGTH]),
            ChatTurn(role="model", content=safe_reply),
        ]
        bounded = new_turns[-self.max_history_messages :]
        with self._lock:
            self._evict_expired(now)
            if session_id not in self._sessions and len(self._sessions) >= self.max_sessions:
                self._sessions.popitem(last=False)
            self._sessions[session_id] = _SessionRecord(turns=bounded, updated_at=now)
            self._sessions.move_to_end(session_id)

    def clear_session(self, session_id: str | None) -> None:
        if not session_id:
            return
        with self._lock:
            self._sessions.pop(session_id, None)
