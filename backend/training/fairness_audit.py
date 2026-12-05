"""Offline fairness audit, branch-proxy review and explanation review of the SAVED models.

Run from repo root:
    python backend/training/fairness_audit.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import joblib  # noqa: E402

from app.ml.preprocessing import load_dataset, split_xy  # noqa: E402
from training.evaluation import STANDARD, jsonable, oof_probabilities  # noqa: E402
from training.fairness import DISCLOSURE, audit_evidence, branch_review, explanation_review  # noqa: E402
from training.modeling import split_train_test  # noqa: E402

MODELS_DIR = BACKEND_DIR / "artifacts"
DOCS_DIR = REPO_ROOT / "docs" / "reports"
ASSETS_DIR = DOCS_DIR / "assets"
REPORT_PATH = MODELS_DIR / "fairness_report.json"
VARIANTS = {"full": True, "early": False}
SEED = 42


def build_report(log=lambda *a: None) -> dict:
    meta = json.loads((MODELS_DIR / "metadata.json").read_text(encoding="utf-8"))
    df = load_dataset(REPO_ROOT / "data" / "student_performance_dataset.csv")
    report = {
        "disclosure": DISCLOSURE,
        "gender_is_model_input": False,
        "source_models": {
            "trained_at": meta["trained_at"],
            "profile": meta["evaluation"]["profile"],
            "variants": {
                v: {
                    "selected_model": meta["variants"][v]["selected_model"],
                    "threshold": meta["variants"][v]["threshold"]["value"],
                }
                for v in VARIANTS
            },
        },
        "variants": {},
    }
    for variant, include_exam in VARIANTS.items():
        log(f"\n=== {variant} model ===")
        X, y, audit = split_xy(df, include_exam)
        X_train, X_test, y_train, y_test = split_train_test(X, y, SEED)
        model = joblib.load(MODELS_DIR / f"placement_{variant}.joblib")
        details = meta["variants"][variant]
        threshold = details["threshold"]["value"]
        p_test = model.predict_proba(X_test)[:, 1]
        oof, _ = oof_probabilities(model, X_train, y_train, STANDARD)
        report["variants"][variant] = {
            "model": details["selected_model"],
            "threshold": threshold,
            "held_out_test": audit_evidence(
                y_test, p_test, threshold, audit.loc[X_test.index],
                "held-out test rows", "the 20% test split, scored by the deployed model", SEED,
            ),
            "training_out_of_fold": audit_evidence(
                y_train, oof, threshold, audit.loc[X_train.index],
                "training out-of-fold rows",
                "the 80% training rows, each scored by a model that did not see it", SEED,
            ),
            "branch_review": branch_review(
                model, X_train, y_train, X_test, audit, audit.loc[X_train.index],
                include_exam, threshold, STANDARD,
            ),
            "explanation_review": explanation_review(model, X_train, X_test, details["baseline"], include_exam),
        }
        log(f"  audited {len(y_test)} test rows and {len(y_train)} out-of-fold training rows")
    return report


def main(quiet: bool = False) -> dict:
    log = (lambda *a: None) if quiet else print
    from training.fairness_render import render_branch_review, render_explanation_method, render_fairness_audit
    from training.reporting import plot_fairness_intervals

    report = jsonable(build_report(log))
    REPORT_PATH.write_text(json.dumps(report, indent=1, allow_nan=False), encoding="utf-8")
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / "FAIRNESS_AUDIT.md").write_text(render_fairness_audit(report), encoding="utf-8")
    (DOCS_DIR / "BRANCH_REVIEW.md").write_text(render_branch_review(report), encoding="utf-8")
    (DOCS_DIR / "EXPLANATION_METHOD.md").write_text(render_explanation_method(report), encoding="utf-8")
    plot_fairness_intervals(report, ASSETS_DIR / "fairness_intervals.png")
    log("Saved fairness report, documents and chart")
    return report


if __name__ == "__main__":
    main()
