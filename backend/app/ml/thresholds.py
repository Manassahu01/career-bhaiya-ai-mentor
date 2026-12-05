"""Decision threshold resolution and binary classification helpers."""

from __future__ import annotations

import os

import numpy as np

DEFAULT_THRESHOLD = 0.5
THRESHOLD_ENV = "PLACEMENT_THRESHOLD"


def _validate_threshold(value, source: str) -> float:
    try:
        t = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{source} must be a number strictly between 0 and 1, got {value!r}") from None
    if not 0.0 < t < 1.0:
        raise ValueError(f"{source} must be a number strictly between 0 and 1, got {value!r}")
    return t


def resolve_threshold(variant: str, details: dict | None = None, environ=None) -> float:
    """Determine the active threshold for a variant.

    Precedence: ``PLACEMENT_THRESHOLD_FULL`` / ``PLACEMENT_THRESHOLD_EARLY`` (per variant),
    then ``PLACEMENT_THRESHOLD`` (both), then metadata threshold, then 0.5 default.
    """
    env = os.environ if environ is None else environ
    for key in (f"{THRESHOLD_ENV}_{variant.upper()}", THRESHOLD_ENV):
        raw = env.get(key)
        if raw not in (None, ""):
            return _validate_threshold(raw, key)
    stored = (details or {}).get("threshold", {}).get("value", DEFAULT_THRESHOLD)
    return _validate_threshold(stored, "metadata threshold")


def decide(probabilities, threshold: float) -> np.ndarray:
    """Return 1 ('Placed') where probability >= threshold."""
    return (np.asarray(probabilities) >= threshold).astype(int)


def decision_label(probability: float, threshold: float) -> str:
    """Convert predicted probability and threshold into the API verdict label."""
    return "Placed" if probability >= threshold else "Not Placed"
