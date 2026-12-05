"""FastAPI dependency providers for runtime artifacts, services, and rate limiting."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from app.core.exceptions import ArtifactError
from app.mentor.retriever import KnowledgeRetriever
from app.ml.artifacts import ModelRuntime
from app.schemas.workspace import AuthUserSummary
from app.services.mentor_service import CareerAssistantService
from app.services.prediction_service import PredictionService
from app.services.rate_limiter import RateLimiter
from app.services.workspace_service import AUTH_COOKIE_NAME, WorkspaceService


def get_runtime(request: Request) -> ModelRuntime:
    return request.app.state.runtime


def get_prediction_service(request: Request) -> PredictionService:
    return request.app.state.prediction_service


def get_mentor_service(request: Request) -> CareerAssistantService:
    return request.app.state.career_assistant


def get_knowledge_retriever(request: Request) -> KnowledgeRetriever:
    return request.app.state.knowledge_retriever


def get_knowledge_catalog(request: Request) -> list[dict[str, Any]]:
    return request.app.state.knowledge_catalog


def get_rate_limiter(request: Request) -> RateLimiter:
    return request.app.state.chat_rate_limiter


def get_workspace_service(request: Request) -> WorkspaceService:
    if not request.app.state.workspace_db.persistent:
        raise HTTPException(status_code=503, detail="Account storage is unavailable.")
    return request.app.state.workspace_service


def get_optional_user(request: Request) -> AuthUserSummary | None:
    service = get_workspace_service(request)
    auth_header = request.headers.get("authorization", "")
    raw_token: str | None = None
    if auth_header.lower().startswith("bearer "):
        raw_token = auth_header[7:].strip() or None
    if raw_token is None:
        raw_token = request.cookies.get(AUTH_COOKIE_NAME, "").strip() or None
    return service.resolve_user_by_token(raw_token)


def get_current_user(request: Request) -> AuthUserSummary:
    user = get_optional_user(request)
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    expected = request.headers.get("x-workspace-owner")
    if expected and expected != user.id:
        raise HTTPException(status_code=409, detail="Workspace session changed. Reopen your workspace.")
    return user


def unavailable_response(runtime: ModelRuntime) -> JSONResponse:
    error = runtime.error or ArtifactError("artifacts_missing", "No model artifacts are loaded.")
    return JSONResponse(status_code=503, content={"error": error.as_dict(), "detail": error.message})
