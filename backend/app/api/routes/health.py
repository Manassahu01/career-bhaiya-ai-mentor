"""Liveness and readiness endpoints (/live, /ready, /health)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.api.dependencies import get_runtime
from app.ml.artifacts import ModelRuntime
from app.schemas.health import LiveResponse
from app.services.model_info_service import build_readiness_payload

router = APIRouter(tags=["health"])


@router.get("/live", response_model=LiveResponse)
def live() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/ready")
def ready(runtime: Annotated[ModelRuntime, Depends(get_runtime)]) -> JSONResponse:
    code, body = build_readiness_payload(runtime)
    return JSONResponse(status_code=code, content=body)


@router.get("/health")
def health_check(runtime: Annotated[ModelRuntime, Depends(get_runtime)]) -> JSONResponse:
    code, body = build_readiness_payload(runtime)
    return JSONResponse(status_code=code, content=body)
