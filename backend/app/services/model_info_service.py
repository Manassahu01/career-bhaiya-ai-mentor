"""Model metadata and readiness summary formatters."""

from __future__ import annotations

from app.ml.artifacts import ModelRuntime


def build_readiness_payload(runtime: ModelRuntime) -> tuple[int, dict]:
    """Return HTTP status code and readiness payload (503 when artifacts are unusable)."""
    if not runtime.ready:
        from app.core.exceptions import ArtifactError

        error = runtime.error or ArtifactError("artifacts_missing", "No model artifacts are loaded.")
        return 503, {"status": "unavailable", "model_loaded": False, "error": error.as_dict()}

    meta = runtime.metadata
    return 200, {
        "status": "ok",
        "model_loaded": True,
        "artifact_schema_version": meta["artifact_schema_version"],
        "feature_count": len(meta["variants"]["full"]["features"]),
        "models": {v: d["selected_model"] for v, d in meta["variants"].items()},
        "compatibility_warnings": runtime.warnings,
    }


def build_model_info_payload(runtime: ModelRuntime) -> dict:
    """Format the ``/model-info`` JSON contract from validated metadata and runtime thresholds."""
    meta = runtime.metadata
    return {
        "trained_at": meta["trained_at"],
        "n_students": meta["n_students"],
        "data_disclosure": meta["data"]["disclosure"],
        "evaluation_profile": meta["evaluation"]["profile"],
        "artifact": {
            "schema_version": meta["artifact_schema_version"],
            "runtime": meta["runtime"],
            "training": {k: meta["training"][k] for k in ("command", "profile", "seed")},
        },
        "variants": {
            variant: {
                "selected_model": d["selected_model"],
                "metrics": d["metrics"],
                "metrics_ci95": d["metrics_ci95"],
                "reference_student": {c: d["baseline"][c] for c in d["features"]},
                "decision_threshold": runtime.thresholds[variant],
                "calibration": d["calibration"]["method"],
                "compared": [
                    {"model": r["model"], "cv_roc_auc": r["cv_roc_auc"], "test_accuracy": r["test_accuracy"]}
                    for r in d["comparison"]
                ],
            }
            for variant, d in meta["variants"].items()
        },
    }
