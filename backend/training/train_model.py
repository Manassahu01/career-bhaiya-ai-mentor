"""Train, compare, evaluate and save the placement models.

Run from repo root:
    python backend/training/train_model.py                      (standard profile)
    python backend/training/train_model.py --profile quick     (smaller budget; for experiments)
    python backend/training/train_model.py --models-dir DIR    (write artifacts elsewhere)
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import joblib  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.inspection import permutation_importance  # noqa: E402

from app.core.exceptions import REGENERATE_COMMAND  # noqa: E402
from app.ml.artifacts import ARTIFACT_SCHEMA_VERSION, FILES, build_manifest, runtime_versions, sha256_file  # noqa: E402
from app.ml.input_checks import fit_input_reference  # noqa: E402
from app.ml.preprocessing import (  # noqa: E402
    DATA_DISCLOSURE,
    NUMERIC_BASE,
    NUMERIC_FULL,
    feature_columns,
    load_dataset_with_report,
    split_xy,
)
from app.ml.thresholds import DEFAULT_THRESHOLD, decide  # noqa: E402
from training.docs_render import render_model_evaluation, render_threshold_analysis  # noqa: E402
from training.evaluation import PROTOCOL, STANDARD, EvalConfig, jsonable, run_variant  # noqa: E402
from training.modeling import baseline_student, split_train_test  # noqa: E402
from training.reporting import (  # noqa: E402
    plot_calibration,
    plot_confusion,
    plot_importance,
    plot_model_comparison_ci,
    plot_roc,
    plot_threshold_tradeoffs,
)

DATA_PATH = REPO_ROOT / "data" / "student_performance_dataset.csv"
MODELS_DIR = BACKEND_DIR / "artifacts"
DOCS_DIR = REPO_ROOT / "docs" / "reports"
ASSETS_DIR = DOCS_DIR / "assets"
SEED = 42
VARIANTS = {"full": True, "early": False}


def _point(block: dict, metric: str):
    return block[metric]["estimate"]


@contextlib.contextmanager
def training_lock(models_dir: Path):
    """One training run per models directory at a time (POSIX advisory lock; released on exit)."""
    models_dir.mkdir(parents=True, exist_ok=True)
    with open(models_dir / ".train.lock", "w") as handle:
        try:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except ImportError:
            pass
        except BlockingIOError:
            raise SystemExit("Another training run is writing to this models directory; wait for it to finish.") from None
        yield


def _atomic(path: Path, write) -> None:
    """Write to a temporary file in the same directory, then rename over the target."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        write(tmp)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def main(quiet: bool = False, profile: str = "standard", models_dir: Path | str | None = None) -> dict:
    log = (lambda *a: None) if quiet else print
    cfg = STANDARD if profile == "standard" else EvalConfig.quick()
    target_dir = Path(models_dir).resolve() if models_dir else MODELS_DIR.resolve()
    publish = cfg.profile == "standard" and target_dir == MODELS_DIR.resolve()
    with training_lock(target_dir):
        return _train(log, cfg, target_dir, publish, quiet)


def _train(log, cfg, models_dir: Path, publish: bool, quiet: bool) -> dict:
    if publish:
        for d in (ASSETS_DIR, DOCS_DIR):
            d.mkdir(parents=True, exist_ok=True)

    df, cleaning_report = load_dataset_with_report(DATA_PATH)
    log(f"Clean dataset: {len(df):,} students, {df['placed'].mean():.1%} placed (profile: {cfg.profile})")
    log(
        f"Cleaning: {cleaning_report['exact_duplicate_rows_removed']} duplicate rows removed, "
        f"{cleaning_report['values_set_to_missing_total']} out-of-range values set to missing "
        f"(in {cleaning_report['records_with_any_out_of_range_value']} records)"
    )

    reports, variants, probas, matrices, importances, y_test_ref = {}, {}, {}, {}, {}, None
    for variant, include_exam in VARIANTS.items():
        log(f"\n=== {variant} model ===")
        X, y, _ = split_xy(df, include_exam)
        X_train, X_test, y_train, y_test = split_train_test(X, y, SEED)
        y_test_ref = y_test
        result = run_variant(X_train, y_train, X_test, y_test, include_exam, cfg, log)
        report, model = result["report"], result["final_model"]
        test = report["test"]
        curves = test.pop("_probabilities")
        threshold = report["threshold"]["value"]
        deployed = test["deployed"]

        perm = permutation_importance(model, X_test, y_test, scoring="roc_auc", n_repeats=10, random_state=SEED, n_jobs=-1)
        importance = sorted(
            ({"feature": c, "importance": float(m)} for c, m in zip(X_test.columns, perm.importances_mean)),
            key=lambda d: d["importance"],
            reverse=True,
        )

        fam, rows = test["families_at_default_threshold"], []
        for r in report["selection"]["rows"]:
            f = fam[r["model"]]
            rows.append({
                **{k: v for k, v in r.items() if k not in ("best_params", "paired_vs_selected")},
                **{
                    f"test_{m}": f[m]["estimate"]
                    for m in (
                        "accuracy", "balanced_accuracy", "precision", "recall", "specificity",
                        "f1", "roc_auc", "average_precision", "brier", "log_loss",
                    )
                },
                "test_roc_auc_ci_low": f["roc_auc"]["ci95"][0],
                "test_roc_auc_ci_high": f["roc_auc"]["ci95"][1],
                "test_accuracy_ci_low": f["accuracy"]["ci95"][0],
                "test_accuracy_ci_high": f["accuracy"]["ci95"][1],
                "best_params": r["best_params"],
            })
        table = pd.DataFrame(rows)
        comparison_csv = table.drop(columns="best_params").assign(variant=variant, threshold_for_test_columns=DEFAULT_THRESHOLD)
        _atomic(models_dir / f"model_comparison_{variant}.csv", lambda p, frame=comparison_csv: frame.to_csv(p, index=False))
        _atomic(models_dir / FILES[variant], lambda p, fitted=model: joblib.dump(fitted, p))
        selected = report["selection"]["selected"]
        sel_row = next(r for r in report["selection"]["rows"] if r["model"] == selected)
        metrics = {
            m: _point(deployed, m)
            for m in (
                "accuracy", "balanced_accuracy", "precision", "recall", "specificity",
                "f1", "roc_auc", "average_precision", "brier", "log_loss",
            )
        }
        metrics.update(
            cv_roc_auc=sel_row["cv_roc_auc"],
            cv_log_loss=sel_row["cv_log_loss"],
            train_accuracy=float((decide(model.predict_proba(X_train)[:, 1], threshold) == y_train).mean()),
            ece=_point(deployed, "ece"),
            brier_skill_score=deployed["brier_skill_score"],
            brier_prevalence_baseline=deployed["prevalence_reference"]["brier"],
            threshold=threshold,
            evaluated_on="held-out test rows of a synthetic demo dataset",
        )
        variants[variant] = {
            "selected_model": selected,
            "best_params": sel_row["best_params"],
            "features": feature_columns(include_exam),
            "baseline": baseline_student(X_train),
            "calibration": {
                "method": report["calibration"]["decision"],
                "fitted_on": "training rows only",
                "rule": report["calibration"]["rule"],
            },
            "threshold": {
                k: report["threshold"][k]
                for k in ("value", "default", "kept_default", "cost_neutral", "criterion", "rule", "selected_on")
            },
            "metrics": metrics,
            "metrics_ci95": {
                m: deployed[m]["ci95"]
                for m in (
                    "accuracy", "balanced_accuracy", "precision", "recall", "specificity",
                    "f1", "roc_auc", "average_precision", "brier", "log_loss",
                )
            },
            "confusion_matrix": [
                [deployed["confusion"]["tn"], deployed["confusion"]["fp"]],
                [deployed["confusion"]["fn"], deployed["confusion"]["tp"]],
            ],
            "comparison": json.loads(table.drop(columns="best_params").to_json(orient="records")),
            "importance": importance,
            "input_reference": fit_input_reference(X_train, NUMERIC_FULL if include_exam else NUMERIC_BASE),
            "fairness": {
                "report_file": "backend/artifacts/fairness_report.json",
                "document": "docs/reports/FAIRNESS_AUDIT.md",
                "gender_is_model_input": False,
                "evidence": "synthetic demo data; not real-world fairness",
            },
            "evaluation": {"profile": cfg.profile, "report_file": "backend/artifacts/evaluation_report.json"},
        }
        reports[variant], probas[variant] = report, curves["families"]
        matrices[variant], importances[variant] = variants[variant]["confusion_matrix"], importance
        log(table[["model", "configs_evaluated", "cv_log_loss", "cv_roc_auc", "test_accuracy", "test_roc_auc"]].round(4).to_string(index=False))
        log(f"Selected: {selected} | calibration: {report['calibration']['decision']} | threshold: {threshold}")

    if publish:
        plot_model_comparison_ci(reports, ASSETS_DIR / "model_comparison.png")
        plot_roc(y_test_ref, probas, ASSETS_DIR / "roc_curves.png")
        plot_confusion(matrices, ASSETS_DIR / "confusion_matrices.png")
        plot_importance(importances, ASSETS_DIR / "feature_importance.png")
        plot_calibration(reports, ASSETS_DIR / "calibration.png")
        plot_threshold_tradeoffs(reports, ASSETS_DIR / "threshold_tradeoffs.png")

    full_report = jsonable({"profile": cfg.profile, "disclosure": DATA_DISCLOSURE, "protocol": PROTOCOL, "variants": reports})
    _atomic(models_dir / "evaluation_report.json", lambda p: p.write_text(json.dumps(full_report, indent=1, allow_nan=False)))
    if publish:
        (DOCS_DIR / "MODEL_EVALUATION.md").write_text(render_model_evaluation(full_report), encoding="utf-8")
        (DOCS_DIR / "THRESHOLD_ANALYSIS.md").write_text(render_threshold_analysis(full_report), encoding="utf-8")

    metadata = {
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "artifact_schema_version": ARTIFACT_SCHEMA_VERSION,
        "runtime": runtime_versions(),
        "sklearn_version": runtime_versions()["libraries"]["scikit-learn"],
        "training": {
            "command": f"{REGENERATE_COMMAND}" + ("" if cfg.profile == "standard" else f" --profile {cfg.profile}"),
            "profile": cfg.profile,
            "seed": SEED,
            "dataset_sha256": sha256_file(DATA_PATH),
            "evaluation_config": dataclasses.asdict(cfg),
        },
        "artifact_files": build_manifest(models_dir),
        "seed": SEED,
        "n_students": int(len(df)),
        "placed_rate": float(df["placed"].mean()),
        "data": {"disclosure": DATA_DISCLOSURE, "source_verified": False, "cleaning": cleaning_report},
        "evaluation": {"profile": cfg.profile, "protocol": PROTOCOL, "real_world_validated": False},
        "variants": variants,
    }
    _atomic(models_dir / FILES["metadata"], lambda p: p.write_text(json.dumps(jsonable(metadata), indent=2, allow_nan=False)))
    log(
        f"\nSaved models, metadata and evaluation report to {models_dir.name}/ ({cfg.profile} profile)"
        + ("; charts and documents regenerated" if publish else "; charts and documents NOT regenerated")
    )
    if publish:
        from training import fairness_audit

        fairness_audit.main(quiet=quiet)
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--profile", choices=["standard", "quick"], default="standard")
    parser.add_argument("--models-dir", default=None, help="write artifacts here instead of backend/artifacts")
    args = parser.parse_args()
    main(profile=args.profile, models_dir=args.models_dir)
