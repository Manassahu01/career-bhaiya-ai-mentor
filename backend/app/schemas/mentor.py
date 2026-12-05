"""Pydantic schemas for the AI Student Mentor endpoint (/api/chat)."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_MESSAGE_LENGTH = 2000
MAX_ASSISTANT_HISTORY_LENGTH = 8000
MAX_HISTORY_MESSAGES = 12
ALLOWED_ROLES = frozenset({"user", "model", "assistant"})
SESSION_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{4,64}")


class ChatMessage(BaseModel):
    """One turn in the active browser session's conversation history."""

    model_config = ConfigDict(extra="forbid")

    role: str = Field(
        min_length=1,
        max_length=16,
        description="Message role: 'user', 'model', or 'assistant'.",
    )
    content: str = Field(
        min_length=1,
        max_length=MAX_ASSISTANT_HISTORY_LENGTH,
        description=f"Message text (1-{MAX_MESSAGE_LENGTH} characters for user turns).",
    )

    @field_validator("role", mode="before")
    @classmethod
    def _validate_role(cls, value):
        if not isinstance(value, str):
            raise ValueError("role must be a string")
        cleaned = value.strip().lower()
        if cleaned not in ALLOWED_ROLES:
            raise ValueError("role must be 'user', 'model', or 'assistant'")
        return cleaned

    @field_validator("content", mode="before")
    @classmethod
    def _validate_content(cls, value):
        if not isinstance(value, str):
            raise ValueError("content must be a string")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("content must not be empty")
        if len(cleaned) > MAX_ASSISTANT_HISTORY_LENGTH:
            raise ValueError(f"content must be at most {MAX_MESSAGE_LENGTH} characters")
        return cleaned


class CareerProfileContext(BaseModel):
    """Optional explicit user-shared career profile context (strictly separate from placement prediction)."""

    model_config = ConfigDict(extra="forbid")

    education_level: str = Field(default="", max_length=120)
    target_role: str = Field(default="", max_length=120)
    current_skills: str = Field(default="", max_length=300)
    career_goals: str = Field(default="", max_length=400)
    preferred_learning_style: str = Field(default="", max_length=100)


class ChatRequest(BaseModel):
    """Request payload for the AI Student Support Assistant endpoint."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "message": "How can I prepare for a Data Analyst job?",
                "history": [],
            }
        },
    )

    message: str = Field(
        min_length=1,
        max_length=MAX_MESSAGE_LENGTH,
        description=f"The student's academic, career, or wellbeing question (1-{MAX_MESSAGE_LENGTH} characters).",
    )
    history: list[ChatMessage] = Field(
        default_factory=list,
        description=f"Bounded recent conversation history from the browser session (up to {MAX_HISTORY_MESSAGES} turns).",
    )
    session_id: str | None = Field(
        default=None,
        description="Optional client session identifier (4-64 alphanumeric/'_'/'-' chars) accepted for compatibility. Guest requests never read or write session history.",
    )
    profile_context: CareerProfileContext | None = Field(
        default=None,
        description="Optional opt-in career profile context explicitly shared by the student for personalization.",
    )
    web_search: Literal["auto", "on", "off"] = Field(
        default="auto",
        description="Web search mode: 'auto' (intelligent routing), 'on' (always search), or 'off' (disabled).",
    )

    @field_validator("message", mode="before")
    @classmethod
    def _validate_message(cls, value):
        if not isinstance(value, str):
            raise ValueError("message must be a string")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("message must not be empty")
        if len(cleaned) > MAX_MESSAGE_LENGTH:
            raise ValueError(f"message must be at most {MAX_MESSAGE_LENGTH} characters")
        return cleaned

    @field_validator("history", mode="before")
    @classmethod
    def _validate_history_length(cls, value):
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("history must be a list of messages")
        if len(value) > MAX_HISTORY_MESSAGES:
            raise ValueError(f"history may contain at most {MAX_HISTORY_MESSAGES} messages")
        return value

    @field_validator("session_id", mode="before")
    @classmethod
    def _validate_session_id(cls, value):
        if value is None or value == "":
            return None
        if not isinstance(value, str):
            raise ValueError("session_id must be a string")
        cleaned = value.strip()
        if not SESSION_ID_PATTERN.fullmatch(cleaned):
            raise ValueError("session_id must be 4-64 characters using letters, digits, '_' or '-'")
        return cleaned


class SourceReference(BaseModel):
    """Traceable reference to a curated knowledge guide or live web search source."""

    source_id: str = Field(description="Stable identifier of the curated or web source.")
    title: str = Field(description="Human-readable document or webpage title.")
    category: str = Field(description="Source category such as career_paths, skills, or web_search.")
    topic: str = Field(default="", description="Specific topic or domain inside the category.")
    section: str = Field(default="", description="Optional heading section or publication label.")
    source_path: str = Field(description="Repository-relative knowledge path or sanitized external HTTPS URL.")
    source_type: Literal["knowledge_base", "web"] = Field(
        default="knowledge_base",
        description="Distinguishes internal curated guides ('knowledge_base') from live Internet sources ('web').",
    )
    citation_index: int | None = Field(default=None, description="Numeric citation marker [1], [2], etc. for web sources.")
    url: str | None = Field(default=None, description="Validated external HTTP/HTTPS URL when source_type='web'.")
    domain: str | None = Field(default=None, description="Display hostname for web citations.")
    published_date: str | None = Field(default=None, description="Publication date when supplied by search results.")
    retrieved_at: str | None = Field(default=None, description="UTC timestamp when the web source was retrieved.")
    excerpt: str = Field(default="", description="Concise plain-text snippet from the retrieved source.")
    document_version: str = Field(default="2.0", description="Knowledge document version string.")
    score: float = Field(ge=0.0, le=1.0, description="Normalized retrieval relevance score.")


class ChatResponse(BaseModel):
    """Public response payload from the AI Career Assistant endpoint (never exposes provider internals)."""

    reply: str = Field(description="Structured guidance from the AI Career Assistant.")
    success: bool = Field(default=True, description="True when the assistant generated a reply.")
    sources: list[SourceReference] = Field(
        default_factory=list,
        description="Curated knowledge-base references retrieved for this answer (empty if general guidance).",
    )
    web_sources: list[SourceReference] = Field(
        default_factory=list,
        description="Live web search citations retrieved for this answer (with [1], [2] markers).",
    )
    grounding_mode: Literal["knowledge_grounded", "general_guidance"] = Field(
        default="general_guidance",
        description="Whether retrieved curated career knowledge supplemented this response.",
    )
    execution_mode: Literal["llm_only", "rag_only", "web_only", "hybrid_rag_web"] = Field(
        default="llm_only",
        description="Which information sources contributed to this response.",
    )
    search_status: Literal[
        "skipped", "ok", "empty", "not_configured", "timeout", "rate_limited", "unavailable"
    ] = Field(default="skipped", description="Outcome of live web search if considered.")
    search_disclosure: str | None = Field(
        default=None,
        description="Honest disclosure shown to the user if live web search was unavailable or empty.",
    )
    session_id: str | None = Field(
        default=None,
        description="Echoed session identifier when session tracking is active.",
    )


class KnowledgeDocumentSummary(BaseModel):
    """Curated career knowledge guide metadata exposed read-only by /api/knowledge."""

    source_id: str
    title: str
    category: str
    topic: str = ""
    audience: str
    source_path: str
    sections: list[str] = Field(default_factory=list)
    summary: str = ""
    chunk_count: int = 0
    document_version: str = "2.0"


class KnowledgeCatalogResponse(BaseModel):
    """Curated career knowledge catalog response."""

    index_available: bool
    document_count: int
    chunk_count: int
    documents: list[KnowledgeDocumentSummary] = Field(default_factory=list)


class ProviderStatusSummary(BaseModel):
    """Non-secret configuration and circuit-breaker availability state for internal diagnostics."""

    configured: bool
    model: str
    fallback_models: list[str] = Field(default_factory=list)
    state: Literal["ready", "cooldown", "not_configured", "unhealthy"] = "not_configured"
    cooldown_remaining_seconds: float = 0.0
    model_explicitly_configured: bool | None = None
    last_error_category: str | None = None


class MentorStatusResponse(BaseModel):
    """Public operational readiness status for the AI Career Assistant (provider-agnostic)."""

    api_key_configured: bool
    assistant_ready: bool = False
    knowledge_index_loaded: bool
    knowledge_document_count: int
    knowledge_chunk_count: int
    retrieval_backend: str = "none"
    streaming_supported: bool = True
    web_search_available: bool = False


class InternalMentorDiagnosticsResponse(BaseModel):
    """Internal backend-only provider routing and RAG diagnostics (never rendered in public UI)."""

    api_key_configured: bool
    assistant_ready: bool = False
    primary_provider: str = "gemini"
    fallback_provider: str = "groq"
    primary_model: str = ""
    fallback_model: str = ""
    providers: dict[str, ProviderStatusSummary] = Field(default_factory=dict)
    knowledge_index_loaded: bool
    knowledge_document_count: int
    knowledge_chunk_count: int
    retrieval_backend: str = "none"
    streaming_supported: bool = True
    web_search_available: bool = False


ALLOWED_CAREER_PLAN_ROLES = frozenset(
    {"data_analyst", "data_scientist", "ml_engineer", "software_engineer"}
)
ALLOWED_PLAN_CATEGORIES = frozenset({"skills", "projects", "interview"})


class CareerPlanRequest(BaseModel):
    """Input payload to generate an approval-ready structured career plan from curated knowledge."""

    model_config = ConfigDict(extra="forbid")

    target_role: str = Field(
        min_length=2,
        max_length=80,
        description="Target role key or role title (e.g., data_analyst, ml_engineer).",
    )
    current_skills: str = Field(default="", max_length=300)
    career_goals: str = Field(default="", max_length=400)
    education_level: str = Field(default="", max_length=120)

    @field_validator("target_role", mode="before")
    @classmethod
    def _clean_role(cls, value):
        if not isinstance(value, str):
            raise ValueError("target_role must be a string")
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("target_role must be at least 2 characters")
        return cleaned


class CareerPlanSuggestedTask(BaseModel):
    """One validated, reviewable career roadmap task proposed by the AI Mentor."""

    category: Literal["skills", "projects", "interview"]
    milestone: str = Field(min_length=2, max_length=60)
    title: str = Field(min_length=6, max_length=180)
    rationale: str = Field(default="", max_length=260)


class CareerPlanResponse(BaseModel):
    """Structured AI Career Action Plan awaiting student review and approval."""

    target_role: str
    summary: str
    tasks: list[CareerPlanSuggestedTask]
    sources: list[SourceReference] = Field(default_factory=list)
    grounding_mode: Literal["knowledge_grounded", "general_guidance"] = "general_guidance"
    success: bool = True
