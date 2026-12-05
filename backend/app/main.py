"""FastAPI application factory and ASGI entry point.

Run locally from repo root:
    uvicorn app.main:app --app-dir backend --reload
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Mapping

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.error_handlers import register_exception_handlers
from app.api.routes import health, mentor, model_info, prediction, workspace
from app.api.public_limits import PublicRequestLimits
from app.core.config import AppSettings, demo_mode, read_merged_env
from app.core.logging import get_logger
from app.db.database import WorkspaceDatabase
from app.mentor.knowledge_loader import load_knowledge_documents
from app.mentor.retriever import KnowledgeRetriever, create_default_retriever
from app.ml.artifacts import ModelRuntime
from app.ml.preprocessing import DATA_DISCLOSURE
from app.services.mentor_service import CareerAssistantService
from app.services.prediction_service import PredictionService
from app.services.rate_limiter import RateLimiter
from app.services.workspace_service import WorkspaceService

log = get_logger("placement")


def _build_knowledge_catalog(knowledge_dir: Path, retriever: KnowledgeRetriever) -> list[dict[str, Any]]:
    """Build read-only curated guide summaries for /api/knowledge."""
    chunk_counts = retriever.source_chunk_counts()

    docs = load_knowledge_documents(knowledge_dir)
    catalog: list[dict[str, Any]] = []
    for doc in docs:
        meta = doc.metadata or {}
        source_id = str(meta.get("source_id") or "")
        sections = [m.group(1).strip() for m in re.finditer(r"^##\s+(.+)$", doc.page_content, re.M)]
        paragraphs = [
            line.strip()
            for line in doc.page_content.splitlines()
            if line.strip() and not line.strip().startswith(("#", "-", "*", "1."))
        ]
        summary = paragraphs[0] if paragraphs else ""
        if len(summary) > 220:
            summary = summary[:217].rstrip() + "..."
        catalog.append(
            {
                "source_id": source_id,
                "title": str(meta.get("title") or source_id),
                "category": str(meta.get("category") or "general"),
                "topic": str(meta.get("topic") or meta.get("category") or "general"),
                "audience": str(meta.get("audience") or "Students"),
                "source_path": str(meta.get("source_path") or ""),
                "sections": sections,
                "body": doc.page_content,
                "summary": summary,
                "chunk_count": chunk_counts.get(source_id, 0),
                "document_version": str(meta.get("document_version") or "2.0"),
            }
        )
    return catalog


def create_app(
    models_dir: Path | str | None = None,
    environ: Mapping[str, str] | None = None,
    assistant_service: CareerAssistantService | None = None,
    knowledge_retriever: KnowledgeRetriever | None = None,
) -> FastAPI:
    """Build the FastAPI application, validating artifacts and knowledge index read-only on startup."""
    # The normal entry point is always guest-only, even with an old .env.
    # Isolated legacy route tests explicitly inject their configuration.
    if environ is None:
        environ = {**read_merged_env(), "CAREER_BHAIYA_DEMO_MODE": "true"}
    elif "CAREER_BHAIYA_DEMO_MODE" not in environ:
        environ = {**environ, "CAREER_BHAIYA_DEMO_MODE": "true"}
    settings = AppSettings.from_env(models_dir=models_dir, environ=environ)

    runtime = ModelRuntime()
    runtime.load(settings.artifacts_dir, environ)
    if not runtime.ready:
        error = runtime.error
        if error is not None:
            log.error("Model artifacts are not usable [%s]: %s | action: %s", error.code, error.message, error.action)
        if settings.strict_startup and error is not None:
            raise error
    else:
        for warning in runtime.warnings:
            log.warning("Artifact compatibility warning: %s", warning)

    app = FastAPI(
        title="Student Placement Prediction API",
        description=(
            "Predicts a student's chance of placement and shows which inputs the estimate is most sensitive to. "
            "Two models are served: a full model, and an early-warning model used when "
            "`exam_score` is omitted (not validated for use before exams). " + DATA_DISCLOSURE
        ),
        version=settings.api_version,
    )

    if knowledge_retriever is not None:
        retriever = knowledge_retriever
    elif assistant_service is not None and hasattr(assistant_service, "retriever"):
        retriever = assistant_service.retriever
    else:
        retriever = create_default_retriever(environ)

    app.state.settings = settings
    app.state.runtime = runtime
    app.state.prediction_service = PredictionService(runtime)
    app.state.knowledge_retriever = retriever
    app.state.knowledge_catalog = _build_knowledge_catalog(settings.knowledge_dir, retriever)
    app.state.career_assistant = assistant_service or CareerAssistantService(
        environ=environ,
        retriever=retriever,
    )
    app.state.chat_rate_limiter = RateLimiter(max_requests=settings.chat_rate_limit_per_minute)
    public_demo = demo_mode(environ)
    app.state.demo_mode = public_demo
    if public_demo:
        env = read_merged_env(environ)
        app.add_middleware(
            PublicRequestLimits,
            concurrent=int(env.get("MENTOR_MAX_CONCURRENT", "2")),
            body_limit=int(env.get("CAREER_BHAIYA_BODY_LIMIT_BYTES", "262144")),
        )
    else:
        app.state.workspace_db = WorkspaceDatabase(settings.workspace_db_path)
        app.state.workspace_service = WorkspaceService(app.state.workspace_db)

    @app.get("/api/runtime")
    def public_runtime():
        return {"demo_mode": public_demo}

    @app.get("/api/health")
    def local_health():
        return {
            "process": "alive",
            "predictor_ready": runtime.ready,
            "account_storage": "disabled" if public_demo else "initialized",
            "assistant": app.state.career_assistant.status_summary(),
            "retrieval_status": retriever.status_note,
        }

    @app.get("/ready/assistant")
    def assistant_readiness():
        status = app.state.career_assistant.status_summary()
        ready = status["assistant_ready"] and status["knowledge_index_loaded"]
        return JSONResponse(status_code=200 if ready else 503, content=status)

    raw_cors = (os.environ if environ is None else environ).get("CAREER_BHAIYA_CORS_ORIGINS", "")
    cors_origins = [
        origin.strip()
        for origin in (
            raw_cors.split(",")
            if raw_cors.strip()
            else ([] if public_demo else ["http://127.0.0.1:5173", "http://localhost:5173"])
        )
        if origin.strip() and origin.strip() != "*"
    ]
    if cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            allow_headers=["Content-Type", "Authorization", "X-Workspace-Owner"],
        )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(model_info.router)
    app.include_router(prediction.router)
    app.include_router(mentor.router)
    if not public_demo:
        app.include_router(workspace.router)
        app.include_router(mentor.diagnostics_router)

    dist_dir = settings.frontend_dist_dir
    dist_assets = dist_dir / "assets"
    if dist_assets.is_dir():
        app.mount("/assets", StaticFiles(directory=dist_assets), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    def serve_spa():
        index_file = dist_dir / "index.html"
        if index_file.is_file():
            return FileResponse(index_file, media_type="text/html")
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": "frontend_not_built",
                    "message": "Frontend build artifacts were not found. Run `npm --prefix frontend run build`.",
                }
            },
        )

    @app.get("/favicon.svg", include_in_schema=False)
    def serve_favicon():
        favicon = dist_dir / "favicon.svg"
        if favicon.is_file():
            return FileResponse(favicon, media_type="image/svg+xml")
        return JSONResponse(status_code=404, content={"detail": "Not found"})

    return app


app = create_app()
