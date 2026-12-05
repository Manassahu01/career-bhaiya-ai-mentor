"""Placement prediction endpoint (/predict)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.dependencies import get_prediction_service, get_runtime, unavailable_response
from app.ml.artifacts import ModelRuntime
from app.schemas.prediction import Prediction, StudentData
from app.services.prediction_service import PredictionService

router = APIRouter(tags=["prediction"])


@router.post("/predict", response_model=Prediction)
def predict_placement(
    student: StudentData,
    runtime: Annotated[ModelRuntime, Depends(get_runtime)],
    prediction_service: Annotated[PredictionService, Depends(get_prediction_service)],
):
    if not runtime.ready:
        return unavailable_response(runtime)
    return prediction_service.predict(student)
