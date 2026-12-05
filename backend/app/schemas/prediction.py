"""Pydantic schemas for placement prediction requests and responses."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.ml.preprocessing import LIMITS

STUDENT_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}")


class StudentData(BaseModel):
    """One student record. ``student_id`` and ``gender`` are accepted but never used (never a model input, never logged)."""

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
        json_schema_extra={
            "example": {
                "branch": "CSE",
                "study_hours": 5.5,
                "attendance": 85,
                "sleep_hours": 7,
                "internet_usage": 3,
                "assignments_completed": 8,
                "previous_score": 78,
                "extracurricular": "Yes",
                "exam_score": 82,
            }
        },
    )

    student_id: str | int | None = Field(
        default=None,
        description=(
            "Optional, ignored by the model and never logged or returned. Dataset-style ids such as 'STU01978' "
            "(letters, digits, '_' or '-', up to 64 characters) are accepted; integers are accepted for older clients."
        ),
    )
    gender: str | None = Field(default=None, description="Ignored by the model (fairness).")
    branch: str = Field(min_length=1)
    study_hours: float = Field(ge=LIMITS["study_hours"][0], le=LIMITS["study_hours"][1])
    attendance: float = Field(ge=LIMITS["attendance"][0], le=LIMITS["attendance"][1])
    sleep_hours: float = Field(ge=LIMITS["sleep_hours"][0], le=LIMITS["sleep_hours"][1])
    internet_usage: float = Field(ge=LIMITS["internet_usage"][0], le=LIMITS["internet_usage"][1])
    assignments_completed: int = Field(ge=0, le=20)
    previous_score: float = Field(ge=0, le=100)
    extracurricular: str = Field(min_length=1)
    exam_score: float | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Optional. If omitted, the early-warning model is used.",
    )

    @field_validator("student_id", mode="before")
    @classmethod
    def _check_student_id(cls, value):
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (str, int)):
            raise ValueError("student_id must be a string like 'STU01978' or an integer")
        text = str(value)
        if not STUDENT_ID_PATTERN.fullmatch(text):
            raise ValueError("student_id may contain only letters, digits, '_' and '-' (1-64 characters)")
        return text


class Factor(BaseModel):
    feature: str
    label: str
    display: str
    impact_points: float = Field(
        description=(
            "Local sensitivity in percentage points: how much this model's probability responds when this one input "
            "is swapped with the reference student's value. Not a causal effect, not a Shapley value, and the values "
            "do not add up exactly to the total difference from the reference student."
        )
    )


class ReferenceItem(BaseModel):
    feature: str
    label: str
    display: str


class Explanation(BaseModel):
    method: str = Field(description="How top_factors were computed.")
    reference_student: list[ReferenceItem] = Field(
        description=(
            "The single synthetic student the factors are measured against (median numbers, most common branch "
            "and extracurricular answer). It is not an average of real students."
        )
    )
    reference_probability: float = Field(description="This model's probability for the reference student.")
    total_change_points: float = Field(description="(probability - reference_probability) in percentage points.")
    sum_of_shown_points: float = Field(description="Sum of the impact_points shown; need not equal total_change_points.")
    note: str


class InputNotice(BaseModel):
    code: str = Field(description="unknown_branch | daily_hours_over_24 | unusual_combination")
    severity: str = Field(description="Always 'notice': the input is valid, just unusual or not fully recognised.")
    message: str


class Prediction(BaseModel):
    placement_status: str = Field(description="'Placed' if the probability reaches decision_threshold.")
    placement_probability: float = Field(description="Probability of the 'Placed' class.")
    decision_threshold: float = Field(description="Threshold applied to the probability (configurable).")
    model_variant: str = Field(description="'full' or 'early'")
    model_name: str
    top_factors: list[Factor]
    explanation: Explanation
    warnings: list[InputNotice] = Field(
        default_factory=list,
        description="Notices about valid but unusual inputs. Their absence does not mean the prediction is reliable.",
    )
    data_notice: str = Field(description="Reminder that the models were trained on synthetic demo data.")
