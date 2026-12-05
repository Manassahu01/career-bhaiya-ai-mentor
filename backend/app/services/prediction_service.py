"""Prediction orchestration service.

Translates validated ``StudentData`` payloads into model inputs, runs inference
on the appropriate variant (``full`` or ``early``), computes local sensitivity
explanations, and attaches informational input notices.
"""

from __future__ import annotations

import pandas as pd
from fastapi import HTTPException

from app.ml.artifacts import ModelRuntime
from app.ml.explanations import (
    EXPLANATION_METHOD,
    EXPLANATION_NOTE,
    explain_prediction_detail,
    reference_student_display,
)
from app.ml.input_checks import evaluate_input_warnings
from app.ml.preprocessing import DATA_DISCLOSURE, clean_branch_value
from app.ml.thresholds import decision_label
from app.schemas.prediction import StudentData


class PredictionService:
    """Stateless inference wrapper operating on a read-only ``ModelRuntime``."""

    def __init__(self, runtime: ModelRuntime) -> None:
        self._runtime = runtime

    def predict(self, student: StudentData) -> dict:
        extracurricular = student.extracurricular.strip().lower()
        if extracurricular not in {"yes", "no"}:
            raise HTTPException(status_code=422, detail="extracurricular must be Yes or No")

        include_exam = student.exam_score is not None
        variant = "full" if include_exam else "early"
        details = self._runtime.metadata["variants"][variant]

        row = {
            "study_hours": student.study_hours,
            "attendance": student.attendance,
            "sleep_hours": student.sleep_hours,
            "internet_usage": student.internet_usage,
            "assignments_completed": student.assignments_completed,
            "previous_score": student.previous_score,
            "extracurricular": int(extracurricular == "yes"),
            "branch": clean_branch_value(student.branch),
        }
        if include_exam:
            row["exam_score"] = student.exam_score

        model = self._runtime.models[variant]
        probability = float(model.predict_proba(pd.DataFrame([row])[details["features"]])[0, 1])
        detail = explain_prediction_detail(model, row, details["baseline"], include_exam=include_exam)
        threshold = self._runtime.thresholds[variant]

        return {
            "placement_status": decision_label(probability, threshold),
            "placement_probability": round(probability, 4),
            "decision_threshold": threshold,
            "model_variant": variant,
            "model_name": details["selected_model"],
            "top_factors": detail["factors"],
            "explanation": {
                "method": EXPLANATION_METHOD,
                "reference_student": reference_student_display(details["baseline"], include_exam),
                "reference_probability": round(detail["reference_probability"], 4),
                "total_change_points": round(detail["total_change_points"], 1),
                "sum_of_shown_points": round(detail["sum_of_shown_points"], 1),
                "note": EXPLANATION_NOTE,
            },
            "warnings": evaluate_input_warnings(row, details.get("input_reference"), row["branch"]),
            "data_notice": DATA_DISCLOSURE,
        }
