"""Notices about unusual (but individually valid) inputs."""

from __future__ import annotations

import numpy as np
from scipy import stats

from app.ml.preprocessing import UNKNOWN

CHI2_QUANTILE = 0.999
HEURISTIC_NOTE = (
    "Simple distance heuristic against the synthetic training rows. It is not a validated "
    "out-of-distribution detector and not a reliability or confidence score."
)
DAILY_HOURS = ("study_hours", "sleep_hours", "internet_usage")


def fit_input_reference(X_train, numeric_columns: list[str]) -> dict:
    """Summary of the training rows used by the combination heuristic (computed at training time)."""
    complete = X_train[numeric_columns].dropna()
    values = complete.to_numpy(dtype=float)
    mean = values.mean(axis=0)
    inverse = np.linalg.pinv(np.cov(values, rowvar=False))
    threshold = float(stats.chi2.ppf(CHI2_QUANTILE, df=len(numeric_columns)))
    centred = values - mean
    d2 = np.einsum("ij,jk,ik->i", centred, inverse, centred)
    out = {
        "method": "squared_mahalanobis_distance",
        "features": list(numeric_columns),
        "mean": mean.tolist(),
        "inverse_covariance": inverse.tolist(),
        "chi_square_quantile": CHI2_QUANTILE,
        "squared_distance_threshold": threshold,
        "training_rows_used": int(len(values)),
        "training_flag_rate": float((d2 > threshold).mean()),
        "note": HEURISTIC_NOTE,
    }
    if all(c in X_train for c in DAILY_HOURS):
        total = X_train[list(DAILY_HOURS)].dropna().sum(axis=1)
        out["daily_hours_total_max_in_training"] = float(total.max())
    return out


def squared_distance(row: dict, reference: dict) -> float:
    x = np.array([float(row[c]) for c in reference["features"]]) - np.array(reference["mean"])
    return float(x @ np.array(reference["inverse_covariance"]) @ x)


def _notice(code: str, message: str) -> dict:
    return {"code": code, "severity": "notice", "message": message}


def evaluate_input_warnings(row: dict, reference: dict | None, branch: str) -> list[dict]:
    """Notices for this request. ``row`` holds the cleaned model inputs; ``branch`` the cleaned branch."""
    notices = []
    if branch == UNKNOWN:
        notices.append(_notice(
            "unknown_branch",
            "The branch was not recognised, so it was treated as unknown. Very few students in the synthetic "
            "training data have an unknown branch, so this estimate rests on little information.",
        ))
    if all(c in row for c in DAILY_HOURS) and sum(float(row[c]) for c in DAILY_HOURS) > 24:
        seen = (reference or {}).get("daily_hours_total_max_in_training")
        notices.append(_notice(
            "daily_hours_over_24",
            "Study, sleep and internet hours add up to more than 24 hours a day. These can overlap, so this is not "
            "necessarily an error, but it is unusual"
            + (f": no student in the synthetic training data exceeded {seen:.0f} hours." if seen else "."),
        ))
    if reference is not None and squared_distance(row, reference) > reference["squared_distance_threshold"]:
        notices.append(_notice(
            "unusual_combination",
            "This combination of values is unusual compared with the synthetic training data, so the estimate may "
            "be less meaningful. This is a simple heuristic, not a validated detector, and the probability is not a "
            "measure of reliability.",
        ))
    return notices
