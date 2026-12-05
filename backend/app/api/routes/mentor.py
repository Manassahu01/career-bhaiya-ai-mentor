"""AI Student Mentor endpoints (/api/chat, /api/chat/stream, /api/mentor/status, /api/knowledge)."""

from __future__ import annotations

import asyncio
import json
from typing import Annotated, Any, Mapping

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse

from app.api.dependencies import (
    get_knowledge_catalog,
    get_knowledge_retriever,
    get_mentor_service,
    get_rate_limiter,
)
from app.core.exceptions import CareerAssistantError
from app.core.logging import get_logger, new_request_id
from app.mentor.retriever import KnowledgeRetriever, RetrievedSource
from app.mentor.web_search import WebSource
from app.schemas.mentor import (
    CareerPlanRequest,
    CareerPlanResponse,
    ChatRequest,
    ChatResponse,
    InternalMentorDiagnosticsResponse,
    KnowledgeCatalogResponse,
    MentorStatusResponse,
    SourceReference,
)
from app.services.mentor_service import CareerAssistantService
from app.services.rate_limiter import RateLimiter

STREAM_START_SECONDS = 40
STREAM_IDLE_SECONDS = 25
STREAM_TOTAL_SECONDS = 65

router = APIRouter(tags=["mentor"])
diagnostics_router = APIRouter(tags=["internal"])
log = get_logger("placement")


def _public_stream_meta(raw_meta: Mapping[str, Any]) -> dict[str, Any]:
    """Strip internal provider/model/fallback keys before emitting SSE meta events to clients."""
    return {
        "request_id": raw_meta.get("request_id"),
        "grounding_mode": raw_meta.get("grounding_mode", "general_guidance"),
        "execution_mode": raw_meta.get("execution_mode", "llm_only"),
        "search_status": raw_meta.get("search_status", "skipped"),
        "search_disclosure": raw_meta.get("search_disclosure"),
        "sources": _serialize_sources(raw_meta.get("sources", [])),
        "web_sources": _serialize_web_sources(raw_meta.get("web_sources", [])),
        "session_id": raw_meta.get("session_id"),
    }


def _public_search_event(raw_search: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "status": raw_search.get("status", "skipped"),
        "execution_mode": raw_search.get("execution_mode", "llm_only"),
        "rag_source_count": int(raw_search.get("rag_source_count", 0) or 0),
        "web_source_count": int(raw_search.get("web_source_count", 0) or 0),
        "sources": _serialize_sources(raw_search.get("sources", [])),
        "web_sources": _serialize_web_sources(raw_search.get("web_sources", [])),
        "disclosure": raw_search.get("disclosure"),
    }


def _serialize_sources(sources: list[RetrievedSource]) -> list[dict[str, Any]]:
    return [
        SourceReference(
            source_id=src.source_id,
            title=src.title,
            category=src.category,
            topic=src.topic or src.category,
            section=src.section,
            source_path=src.source_path,
            source_type="knowledge_base",
            excerpt=src.excerpt,
            document_version=src.document_version,
            score=src.score,
        ).model_dump()
        for src in sources
    ]


def _serialize_web_sources(web_sources: list[WebSource]) -> list[dict[str, Any]]:
    return [SourceReference(**src.to_public_dict()).model_dump() for src in web_sources]


def _rate_limit_response(req_id: str) -> JSONResponse:
    msg = "Too many chat requests in a short window. Please wait a moment before sending another message."
    log.warning(
        "chat_request_failed request_id=%s stage=rate_limit model=none retry_attempt=0 attempt=0/0 "
        "http_status=429 error_category=rate_limit_exceeded exception_type=RateLimitExceeded duration_ms=0.0",
        req_id,
    )
    return JSONResponse(
        status_code=429,
        headers={"X-Request-ID": req_id},
        content={
            "success": False,
            "detail": msg,
            "error": {"code": "rate_limit_exceeded", "message": msg},
        },
    )


def _format_sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.get("/api/mentor/status", response_model=MentorStatusResponse)
def mentor_status(
    mentor_service: Annotated[CareerAssistantService, Depends(get_mentor_service)],
) -> dict[str, Any]:
    """Report public assistant readiness and knowledge index status without exposing provider names."""
    return mentor_service.status_summary()


@diagnostics_router.get("/api/internal/mentor-diagnostics", response_model=InternalMentorDiagnosticsResponse)
def internal_mentor_diagnostics(
    mentor_service: Annotated[CareerAssistantService, Depends(get_mentor_service)],
) -> dict[str, Any]:
    """Internal backend-only provider routing and RAG diagnostics (not used by normal student UI)."""
    return mentor_service.diagnostics_summary()


@router.get("/api/knowledge/{source_id}")
def read_guide(source_id: str, catalog: Annotated[list[dict[str, Any]], Depends(get_knowledge_catalog)]) -> dict[str, str]:
    """Resolve a public guide by catalog ID without accepting a filesystem path."""
    for guide in catalog:
        if guide["source_id"] == source_id:
            return {"title": guide["title"], "body": guide["body"]}
    raise HTTPException(status_code=404, detail="Guide not found")


@router.get("/api/knowledge", response_model=KnowledgeCatalogResponse)
def list_curated_knowledge(
    retriever: Annotated[KnowledgeRetriever, Depends(get_knowledge_retriever)],
    catalog: Annotated[list[dict[str, Any]], Depends(get_knowledge_catalog)],
    category: str | None = None,
    topic: str | None = None,
) -> dict[str, Any]:
    """Return read-only metadata for curated Career Bhaiya knowledge guides."""
    manifest = retriever.manifest
    filtered = catalog
    if category:
        cat_l = category.strip().lower()
        filtered = [d for d in filtered if str(d.get("category", "")).strip().lower() == cat_l]
    if topic:
        top_l = topic.strip().lower()
        filtered = [d for d in filtered if str(d.get("topic", "")).strip().lower() == top_l]
    return {
        "index_available": retriever.available,
        "document_count": len(filtered),
        "chunk_count": int(manifest.get("chunk_count", 0) or 0),
        "documents": filtered,
    }


@router.post("/api/chat", response_model=ChatResponse)
async def chat_with_career_assistant(
    payload: ChatRequest,
    request: Request,
    mentor_service: Annotated[CareerAssistantService, Depends(get_mentor_service)],
    rate_limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
):
    req_id = new_request_id()
    client_host = request.client.host if request.client and request.client.host else "local"
    if not rate_limiter.allow(client_host):
        return _rate_limit_response(req_id)

    history_dicts = [{"role": item.role, "content": item.content} for item in payload.history]
    profile_dict = payload.profile_context.model_dump() if payload.profile_context is not None else None
    try:
        result = await mentor_service.agenerate_reply(
            payload.message,
            history_dicts,
            session_id=None if request.app.state.demo_mode else payload.session_id,
            profile_context=profile_dict,
            web_search=payload.web_search,
            request_id=req_id,
        )
    except CareerAssistantError as error:
        return JSONResponse(
            status_code=error.status_code,
            headers={"X-Request-ID": req_id},
            content={
                "success": False,
                "detail": error.message,
                "error": error.as_dict(),
            },
        )
    except ValueError as error:
        msg = str(error)
        return JSONResponse(
            status_code=422,
            headers={"X-Request-ID": req_id},
            content={
                "success": False,
                "detail": [{"loc": ["body"], "msg": msg, "type": "value_error"}],
                "error": {"code": "invalid_input", "message": msg, "fields": ["body"]},
            },
        )

    response_payload = {
        "reply": result.reply,
        "success": True,
        "sources": _serialize_sources(result.sources),
        "web_sources": _serialize_web_sources(result.web_sources),
        "grounding_mode": result.grounding_mode,
        "execution_mode": result.execution_mode,
        "search_status": result.search_status,
        "search_disclosure": result.search_disclosure,
        "session_id": result.session_id,
    }
    return JSONResponse(
        status_code=200,
        headers={"X-Request-ID": req_id},
        content=response_payload,
    )


@router.post("/api/chat/stream")
async def stream_career_assistant(
    payload: ChatRequest,
    request: Request,
    mentor_service: Annotated[CareerAssistantService, Depends(get_mentor_service)],
    rate_limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
):
    """Stream AI Student Mentor guidance over Server-Sent Events (SSE)."""
    req_id = new_request_id()
    client_host = request.client.host if request.client and request.client.host else "local"
    if not rate_limiter.allow(client_host):
        return _rate_limit_response(req_id)

    history_dicts = [{"role": item.role, "content": item.content} for item in payload.history]
    profile_dict = payload.profile_context.model_dump() if payload.profile_context is not None else None

    stream_iter = mentor_service.astream_reply(
        payload.message,
        history_dicts,
        session_id=None if request.app.state.demo_mode else payload.session_id,
        profile_context=profile_dict,
        web_search=payload.web_search,
        request_id=req_id,
    )

    try:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + STREAM_TOTAL_SECONDS
        first_event = await asyncio.wait_for(anext(stream_iter), timeout=STREAM_START_SECONDS)
    except (TimeoutError, StopAsyncIteration):
        await stream_iter.aclose()
        return JSONResponse(status_code=504, content={"error": {"code": "stream_timeout", "message": "The assistant took too long to start. Please retry."}})
    except CareerAssistantError as error:
        return JSONResponse(
            status_code=error.status_code,
            headers={"X-Request-ID": req_id},
            content={
                "success": False,
                "detail": error.message,
                "error": error.as_dict(),
            },
        )
    except ValueError as error:
        msg = str(error)
        return JSONResponse(
            status_code=422,
            headers={"X-Request-ID": req_id},
            content={
                "success": False,
                "detail": [{"loc": ["body"], "msg": msg, "type": "value_error"}],
                "error": {"code": "invalid_input", "message": msg, "fields": ["body"]},
            },
        )

    async def event_generator():
        try:
            for item in (first_event,):
                if item["event"] == "meta":
                    yield _format_sse("meta", _public_stream_meta(item["data"]))
                elif item["event"] == "search":
                    yield _format_sse("search", _public_search_event(item["data"]))
            while True:
                try:
                    item = await asyncio.wait_for(anext(stream_iter), timeout=min(STREAM_IDLE_SECONDS, max(0, deadline - loop.time())))
                except StopAsyncIteration:
                    break
                if await request.is_disconnected():
                    break
                ev_name = item["event"]
                ev_data = item["data"]
                if ev_name == "done":
                    done_payload = {
                        "reply": ev_data.reply,
                        "success": True,
                        "sources": _serialize_sources(ev_data.sources),
                        "web_sources": _serialize_web_sources(ev_data.web_sources),
                        "grounding_mode": ev_data.grounding_mode,
                        "execution_mode": ev_data.execution_mode,
                        "search_status": ev_data.search_status,
                        "search_disclosure": ev_data.search_disclosure,
                        "session_id": ev_data.session_id,
                    }
                    yield _format_sse("done", done_payload)
                elif ev_name == "meta":
                    yield _format_sse("meta", _public_stream_meta(ev_data))
                elif ev_name == "search":
                    yield _format_sse("search", _public_search_event(ev_data))
                else:
                    yield _format_sse(ev_name, ev_data)
        except CareerAssistantError as error:
            yield _format_sse(
                "error",
                {
                    "status_code": error.status_code,
                    "code": error.code,
                    "message": error.message,
                    "interrupted": error.code == "stream_interrupted",
                    "retryable": error.retryable,
                },
            )
        except TimeoutError:
            yield _format_sse("error", {"status_code": 504, "code": "stream_interrupted",
                "message": "The assistant stopped responding. Retry to start a fresh answer.", "interrupted": True, "retryable": True})
        except Exception:
            yield _format_sse(
                "error",
                {
                    "status_code": 503,
                    "code": "provider_unavailable",
                    "message": "Streaming response was interrupted. Please press Retry.",
                    "retryable": True,
                },
            )

        finally:
            await stream_iter.aclose()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "X-Request-ID": req_id,
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/api/career-plan", response_model=CareerPlanResponse)
async def generate_career_plan(
    payload: CareerPlanRequest,
    request: Request,
    mentor_service: Annotated[CareerAssistantService, Depends(get_mentor_service)],
    rate_limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
):
    """Generate a validated, knowledge-grounded structured career plan for explicit student approval."""
    req_id = new_request_id()
    client_host = request.client.host if request.client and request.client.host else "local"
    if not rate_limiter.allow(client_host):
        return _rate_limit_response(req_id)

    try:
        result = await mentor_service.agenerate_career_plan(
            target_role=payload.target_role,
            current_skills=payload.current_skills,
            career_goals=payload.career_goals,
            education_level=payload.education_level,
            request_id=req_id,
        )
    except CareerAssistantError as error:
        return JSONResponse(
            status_code=error.status_code,
            headers={"X-Request-ID": req_id},
            content={
                "success": False,
                "detail": error.message,
                "error": error.as_dict(),
            },
        )
    except ValueError as error:
        msg = str(error)
        return JSONResponse(
            status_code=422,
            headers={"X-Request-ID": req_id},
            content={
                "success": False,
                "detail": [{"loc": ["body"], "msg": msg, "type": "value_error"}],
                "error": {"code": "invalid_input", "message": msg, "fields": ["body"]},
            },
        )

    return JSONResponse(
        status_code=200,
        headers={"X-Request-ID": req_id},
        content={
            "target_role": result.target_role,
            "summary": result.summary,
            "tasks": [t.model_dump() for t in result.tasks],
            "sources": _serialize_sources(result.sources),
            "grounding_mode": result.grounding_mode,
            "success": True,
        },
    )
