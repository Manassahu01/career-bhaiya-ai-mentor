"""Tests for the training-only data audit (training/audit.py)."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from app.ml.preprocessing import UNKNOWN, load_dataset, load_dataset_with_report, split_xy
from training import audit
from training.modeling import build_preprocessor, split_train_test

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA = REPO_ROOT / "data" / "student_performance_dataset.csv"


def test_holm_adjustment():
    assert np.allclose(audit.holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])
    assert audit.holm([0.9]) == [0.9]
    assert max(audit.holm([0.5, 0.6])) <= 1.0


def test_paired_difference_detects_a_consistent_shift_and_not_noise():
    rng = np.random.default_rng(0)
    base = rng.normal(0.4, 0.01, 15)
    shifted = audit.paired_difference(base + 0.05 + rng.normal(0, 0.001, 15), base, 8000, 2000)
    noise = audit.paired_difference(base + rng.normal(0, 0.01, 15), base, 8000, 2000)
    assert shifted["p"] < 0.05 and shifted["ci95"][0] > 0
    assert noise["p"] > 0.05 and noise["ci95"][0] < 0 < noise["ci95"][1]


def test_audit_sees_training_rows_only():
    df = load_dataset(DATA)
    X, y, _ = split_xy(df, True)
    X_train, X_test, _, _ = split_train_test(X, y, 42)
    seen, _ = audit.training_frame(df, True, 42)
    assert set(seen.index) == set(X_train.index)
    assert set(seen.index).isdisjoint(X_test.index)
    early, _ = audit.training_frame(df, False, 42)
    assert set(early.index) == set(seen.index)


def test_missingness_summary_on_a_known_frame():
    rng = np.random.default_rng(1)
    n = 200
    X = pd.DataFrame({
        "study_hours": [np.nan] * 40 + list(rng.uniform(1, 10, n - 40)),
        "attendance": rng.uniform(50, 100, n),
        "sleep_hours": rng.uniform(5, 9, n),
        "internet_usage": rng.uniform(1, 8, n),
        "assignments_completed": rng.integers(0, 20, n),
        "previous_score": rng.uniform(40, 95, n),
        "exam_score": rng.uniform(40, 95, n),
        "extracurricular": rng.integers(0, 2, n),
        "branch": ["CSE"] * (n - 20) + [UNKNOWN] * 20,
    })
    y = pd.Series([1] * 36 + [0] * 4 + list(rng.integers(0, 2, n - 40)))
    summary = audit.missingness_summary(X, y)
    by_col = {r["column"]: r for r in summary["columns"]}
    assert by_col["study_hours"]["n_missing"] == 40
    assert by_col["branch"]["n_missing"] == 20
    assert by_col["study_hours"]["holm_p"] < 0.01
    assert "holm_p" not in by_col["attendance"]


def test_audit_only_preprocessor_options():
    X = pd.DataFrame([{
        "study_hours": np.nan, "attendance": 80.0, "sleep_hours": 7.0, "internet_usage": 3.0,
        "assignments_completed": 10.0, "previous_score": 70.0, "exam_score": 75.0,
        "extracurricular": 1, "branch": "CSE",
    }, {
        "study_hours": 5.0, "attendance": 70.0, "sleep_hours": 6.0, "internet_usage": 4.0,
        "assignments_completed": 8.0, "previous_score": 65.0, "exam_score": 70.0,
        "extracurricular": 0, "branch": "IT",
    }])
    with_ind = build_preprocessor(True, add_missing_indicator=True).fit_transform(X)
    without_ind = build_preprocessor(True).fit_transform(X)
    assert with_ind.shape[1] == without_ind.shape[1] + 1
    reduced = build_preprocessor(True, drop=tuple(audit.CANDIDATE_REDUNDANT)).fit_transform(X)
    assert reduced.shape[1] == without_ind.shape[1] - len(audit.CANDIDATE_REDUNDANT)


def test_committed_audit_results_match_the_current_cleaning_report():
    committed = json.loads((REPO_ROOT / "data" / "data_audit_results.json").read_text())
    assert committed["cleaning"] == load_dataset_with_report(DATA)[1]


def test_run_audit_smoke_on_a_sample_is_json_serialisable():
    df = load_dataset(DATA).sample(1200, random_state=0).reset_index(drop=True)
    out = audit.run_audit(df, n_repeats=1, n_boot=30)
    json.dumps(out)
    assert out["scope"]["uses_test_rows"] is False
    assert set(out["redundancy"]) >= {"full", "early", "vif_full", "vif_early", "ablation"}
    assert len(out["missing_indicator_validation"]) == 4
