"""Local two-point feature sensitivity explanations against a synthetic reference student."""

from __future__ import annotations

import pandas as pd

from app.ml.preprocessing import LABELS, UNITS, feature_columns

EXPLANATION_METHOD = (
    "local feature sensitivity against a reference student "
    "(two-point approximation; not causal, not Shapley, not additive)"
)
EXPLANATION_NOTE = (
    "These numbers describe how this model's output responds to one input at a time, relative to a reference student. "
    "They are not causes, do not add up exactly, and do not show that changing an input would change a real student's outcome."
)


def _display(feature: str, value) -> str:
    if feature == "extracurricular":
        return "Yes" if int(value) else "No"
    if feature == "branch":
        return str(value)
    value = float(value)
    return f"{value:.0f}{UNITS[feature]}" if value.is_integer() else f"{value:.1f}{UNITS[feature]}"


def explain_prediction_detail(model, row: dict, baseline: dict, include_exam: bool = True, top_k: int = 4) -> dict:
    """Compute local two-point feature sensitivity relative to one reference student."""
    columns = feature_columns(include_exam)
    base_row = {c: baseline[c] for c in columns}
    backward, forward = [], []
    for column in columns:
        swapped = dict(row)
        swapped[column] = baseline[column]
        backward.append(swapped)
        moved = dict(base_row)
        moved[column] = row[column]
        forward.append(moved)
    frame = pd.DataFrame([row, base_row, *backward, *forward])[columns]
    p = model.predict_proba(frame)[:, 1]
    p_actual, p_base = float(p[0]), float(p[1])
    p_backward, p_forward = p[2:2 + len(columns)], p[2 + len(columns):]

    factors = []
    for i, column in enumerate(columns):
        raw = float(0.5 * ((p_actual - p_backward[i]) + (p_forward[i] - p_base)) * 100)
        factors.append({
            "feature": column,
            "label": LABELS[column],
            "display": _display(column, row[column]),
            "impact_points": round(raw, 1),
            "impact_raw": raw,
        })
    factors.sort(key=lambda f: abs(f["impact_raw"]), reverse=True)
    shown = factors[:top_k]
    return {
        "factors": [{k: v for k, v in f.items() if k != "impact_raw"} for f in shown],
        "all_factors": factors,
        "probability": p_actual,
        "reference_probability": p_base,
        "total_change_points": (p_actual - p_base) * 100,
        "sum_all_points": sum(f["impact_raw"] for f in factors),
        "sum_of_shown_points": sum(f["impact_raw"] for f in shown),
    }


def reference_student_display(baseline: dict, include_exam: bool = True) -> list[dict]:
    """Return the reference student in readable form for the API response and UI."""
    return [{"feature": c, "label": LABELS[c], "display": _display(c, baseline[c])} for c in feature_columns(include_exam)]


def explain_prediction(model, row: dict, baseline: dict, include_exam: bool = True, top_k: int = 4) -> list[dict]:
    """Return the top-k local sensitivities."""
    return explain_prediction_detail(model, row, baseline, include_exam, top_k)["factors"]
