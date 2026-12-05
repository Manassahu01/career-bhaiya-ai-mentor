"""Model metadata endpoint (/model-info)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.dependencies import get_runtime, unavailable_response
from app.ml.artifacts import ModelRuntime
from app.services.model_info_service import build_model_info_payload

router = APIRouter(tags=["model-info"])


@router.get("/model-info")
def model_info(runtime: Annotated[ModelRuntime, Depends(get_runtime)]):
    if not runtime.ready:
        return unavailable_response(runtime)
    return build_model_info_payload(runtime)
