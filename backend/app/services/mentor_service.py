"""Service facade for the LangChain-powered AI Student Support & Career Mentor.

Strictly isolated from the ML placement prediction pipeline:
  * Never receives student placement predictions, simulator inputs, or explanations automatically.
  * Delegates retrieval, prompt formatting, session isolation, and Gemini execution to ``app.mentor``.
  * Preserves backward-compatible ``generate_reply`` (sync), ``agenerate_reply`` (async),
    and ``astream_reply`` (SSE token streaming) interfaces.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping

from google.genai import types as genai_types

from app.core.config import (
    resolve_max_retries,
    resolve_session_history_limit,
    resolve_session_ttl_seconds,
)
from app.mentor.model_factory import ProviderModelFactory
from app.mentor.pipeline import CareerPlanPipelineResult, MentorPipeline, MentorPipelineResult, validate_user_message
from app.mentor.prompts import SYSTEM_INSTRUCTION
from app.mentor.provider_router import ProviderRouter
from app.mentor.retriever import KnowledgeRetriever, RetrievedSource, create_default_retriever
from app.mentor.session_store import ChatTurn, SessionHistoryStore, normalize_turn_role, validate_history_turns
from app.mentor.web_search import TavilyWebSearchService, WebSearchMode, WebSource

__all__ = [
    "AssistantResult",
    "CareerAssistantService",
    "ChatTurn",
    "SYSTEM_INSTRUCTION",
    "normalize_role",
    "validate_and_build_contents",
]


def normalize_role(role: str) -> str:
    """Normalize client role names to Gemini SDK / conversation turn roles."""
    return normalize_turn_role(role)


@dataclass(frozen=True)
class AssistantResult:
    """Result returned by ``CareerAssistantService`` to API routes."""

    reply: str
    model: str
    provider: str = "gemini"
    sources: list[RetrievedSource] = field(default_factory=list)
    web_sources: list[WebSource] = field(default_factory=list)
    grounding_mode: str = "general_guidance"
    execution_mode: str = "llm_only"
    search_status: str = "skipped"
    search_disclosure: str | None = None
    session_id: str | None = None
    request_id: str = ""
    attempts: int = 1
    duration_ms: float = 0.0
    fallback_used: bool = False
    fallback_reason: str | None = None

    @classmethod
    def from_pipeline_result(cls, result: MentorPipelineResult) -> AssistantResult:
        return cls(
            reply=result.reply,
            model=result.model,
            provider=result.provider,
            sources=list(result.sources),
            web_sources=list(result.web_sources),
            grounding_mode=result.grounding_mode,
            execution_mode=result.execution_mode,
            search_status=result.search_status,
            search_disclosure=result.search_disclosure,
            session_id=result.session_id,
            request_id=result.request_id,
            attempts=result.attempts,
            duration_ms=result.duration_ms,
            fallback_used=result.fallback_used,
            fallback_reason=result.fallback_reason,
        )


def validate_and_build_contents(
    message: str,
    history: list[dict[str, str] | ChatTurn] | None = None,
) -> list[genai_types.Content]:
    """Validate message and bounded history, returning SDK Content objects for compatibility checks."""
    cleaned_message = validate_user_message(message)
    turns = validate_history_turns(history)
    contents = [
        genai_types.Content(
            role=turn.role,
            parts=[genai_types.Part.from_text(text=turn.content)],
        )
        for turn in turns
    ]
    contents.append(
        genai_types.Content(
            role="user",
            parts=[genai_types.Part.from_text(text=cleaned_message)],
        )
    )
    return contents


class CareerAssistantService:
    """Application service coordinating retrieval, session history, and dual-provider LangChain execution."""

    def __init__(
        self,
        environ: Mapping[str, str] | None = None,
        client_factory: Callable[..., Any] | None = None,
        groq_client_factory: Callable[..., Any] | None = None,
        dotenv_path: Path | None = None,
        max_retries: int | None = None,
        retry_base_delay: float | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        cooldown_seconds: float | None = None,
        clock_fn: Callable[[], float] = time.monotonic,
        retriever: KnowledgeRetriever | None = None,
        session_store: SessionHistoryStore | None = None,
        web_search_service: TavilyWebSearchService | None = None,
        web_client_factory: Callable[[str], Any] | None = None,
    ):
        self._environ = environ
        self._dotenv_path = dotenv_path
        self.retriever = retriever if retriever is not None else create_default_retriever(environ)
        self.session_store = session_store or SessionHistoryStore(
            max_history_messages=resolve_session_history_limit(environ, dotenv_path),
            ttl_seconds=resolve_session_ttl_seconds(environ, dotenv_path),
        )
        self._model_factory = ProviderModelFactory(
            gemini_client_factory=client_factory,
            groq_client_factory=groq_client_factory,
        )
        self.provider_router = ProviderRouter(
            environ=environ,
            dotenv_path=dotenv_path,
            cooldown_seconds=cooldown_seconds,
            clock_fn=clock_fn,
        )
        self._web_search = web_search_service or TavilyWebSearchService(
            environ=environ,
            dotenv_path=dotenv_path,
            client_factory=web_client_factory,
        )
        self._pipeline = MentorPipeline(
            retriever=self.retriever,
            session_store=self.session_store,
            model_factory=self._model_factory,
            provider_router=self.provider_router,
            environ=environ,
            dotenv_path=dotenv_path,
            max_retries=max_retries if max_retries is not None else resolve_max_retries(environ, dotenv_path),
            retry_base_delay=retry_base_delay,
            sleep_fn=sleep_fn,
            web_search_service=self._web_search,
        )

    def status_summary(self) -> dict[str, Any]:
        """Return public-safe readiness without exposing model or provider internals."""
        router_status = self.provider_router.readiness_summary()
        manifest = self.retriever.manifest
        return {
            "api_key_configured": bool(router_status.get("api_key_configured", False)),
            "assistant_ready": bool(router_status.get("assistant_ready", False)),
            "knowledge_index_loaded": self.retriever.available,
            "knowledge_document_count": int(manifest.get("document_count", 0) or 0),
            "knowledge_chunk_count": int(manifest.get("chunk_count", 0) or 0),
            "retrieval_backend": str(manifest.get("index_backend") or "none"),
            "streaming_supported": True,
            "web_search_available": self._web_search.is_configured(),
        }

    def diagnostics_summary(self) -> dict[str, Any]:
        """Return internal provider-router and RAG telemetry strictly for backend diagnostics."""
        router_status = self.provider_router.readiness_summary()
        manifest = self.retriever.manifest
        return {
            **router_status,
            "knowledge_index_loaded": self.retriever.available,
            "knowledge_document_count": int(manifest.get("document_count", 0) or 0),
            "knowledge_chunk_count": int(manifest.get("chunk_count", 0) or 0),
            "retrieval_backend": str(manifest.get("index_backend") or "none"),
            "streaming_supported": True,
            "web_search_available": self._web_search.is_configured(),
        }

    def generate_reply(
        self,
        message: str,
        history: list[dict[str, str] | ChatTurn] | None = None,
        *,
        session_id: str | None = None,
        profile_context: dict[str, str] | None = None,
        web_search: WebSearchMode = "auto",
        request_id: str | None = None,
    ) -> AssistantResult:
        """Synchronously run the LangChain mentor pipeline and return an ``AssistantResult``."""
        result = self._pipeline.run(
            message,
            history,
            session_id=session_id,
            profile_context=profile_context,
            web_search=web_search,
            request_id=request_id,
        )
        return AssistantResult.from_pipeline_result(result)

    async def agenerate_reply(
        self,
        message: str,
        history: list[dict[str, str] | ChatTurn] | None = None,
        *,
        session_id: str | None = None,
        profile_context: dict[str, str] | None = None,
        web_search: WebSearchMode = "auto",
        request_id: str | None = None,
    ) -> AssistantResult:
        """Asynchronously run the LangChain mentor pipeline and return an ``AssistantResult``."""
        result = await self._pipeline.arun(
            message,
            history,
            session_id=session_id,
            profile_context=profile_context,
            web_search=web_search,
            request_id=request_id,
        )
        return AssistantResult.from_pipeline_result(result)

    async def astream_reply(
        self,
        message: str,
        history: list[dict[str, str] | ChatTurn] | None = None,
        *,
        session_id: str | None = None,
        profile_context: dict[str, str] | None = None,
        web_search: WebSearchMode = "auto",
        request_id: str | None = None,
    ):
        """Stream structured SSE events (search, meta, token, done) from the LangChain mentor pipeline."""
        async for evt in self._pipeline.astream(
            message,
            history,
            session_id=session_id,
            profile_context=profile_context,
            web_search=web_search,
            request_id=request_id,
        ):
            yield evt

    async def agenerate_career_plan(
        self,
        *,
        target_role: str,
        current_skills: str = "",
        career_goals: str = "",
        education_level: str = "",
        request_id: str | None = None,
    ) -> CareerPlanPipelineResult:
        """Generate a structured, curated-knowledge-grounded career action plan for student approval."""
        return await self._pipeline.agenerate_career_plan(
            target_role=target_role,
            current_skills=current_skills,
            career_goals=career_goals,
            education_level=education_level,
            request_id=request_id,
        )
