"""Tests for the documented cleaning policy (out-of-range -> missing, no silent clipping)."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app import main as service
from app.ml.preprocessing import (
    DATA_DISCLOSURE,
    LIMITS,
    NUMERIC_FULL,
    UNKNOWN,
    clean_dataset,
    feature_columns,
    load_dataset,
    load_dataset_with_report,
)
from training.modeling import build_preprocessor

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA = REPO_ROOT / "data" / "student_performance_dataset.csv"

BASE = {
    "student_id": "STU00001", "gender": "Female", "branch": "CSE", "study_hours": 3.5,
    "attendance": 75.0, "sleep_hours": 7.0, "internet_usage": 4.0, "assignments_completed": 12.0,
    "previous_score": 60.0, "extracurricular": "Yes", "exam_score": 60.0, "placement_status": "Placed",
}


def make(*overrides: dict) -> pd.DataFrame:
    rows = []
    for i, change in enumerate(overrides):
        rows.append({**BASE, "student_id": f"STU{i + 1:05d}", **change})
    return pd.DataFrame(rows)


def test_out_of_range_values_become_missing_not_clipped():
    raw = make({"study_hours": 21.3, "sleep_hours": 1.0, "internet_usage": 19.0})
    df, report = clean_dataset(raw)
    row = df.iloc[0]
    assert np.isnan(row["study_hours"]) and np.isnan(row["sleep_hours"]) and np.isnan(row["internet_usage"])
    assert row["study_hours"] != LIMITS["study_hours"][1]
    assert row["attendance"] == 75.0 and row["exam_score"] == 60.0
    rules = report["numeric_rules"]
    assert rules["study_hours"]["above_range"] == 1 and rules["sleep_hours"]["below_range"] == 1
    assert rules["internet_usage"]["above_range"] == 1
    assert report["values_set_to_missing_total"] == 3 and report["records_with_any_out_of_range_value"] == 1


@pytest.mark.parametrize("column", list(LIMITS))
def test_values_on_the_range_limits_are_kept(column):
    low, high = LIMITS[column]
    df, report = clean_dataset(make({column: low}, {column: high}))
    assert df[column].tolist() == [low, high]
    assert report["numeric_rules"][column]["values_set_to_missing"] == 0
    assert report["numeric_rules"][column]["values_at_range_boundary_kept"] == 2


@pytest.mark.parametrize("column", list(LIMITS))
def test_values_just_outside_the_limits_become_missing(column):
    low, high = LIMITS[column]
    df, report = clean_dataset(make({column: low - 0.01}, {column: high + 0.01}))
    assert df[column].isna().all()
    assert report["numeric_rules"][column]["below_range"] == 1
    assert report["numeric_rules"][column]["above_range"] == 1


def test_plausible_extreme_values_inside_the_range_are_preserved():
    df, _ = clean_dataset(make({"study_hours": 11.9, "sleep_hours": 3.1, "internet_usage": 11.9}))
    assert df.loc[0, ["study_hours", "sleep_hours", "internet_usage"]].tolist() == [11.9, 3.1, 11.9]


def test_non_numeric_value_is_set_to_missing_and_counted():
    df, report = clean_dataset(make({"attendance": "n/a"}))
    assert np.isnan(df.loc[0, "attendance"])
    assert report["numeric_rules"]["attendance"]["non_numeric_set_to_missing"] == 1


def test_missing_values_stay_missing_and_rows_are_kept():
    raw = make({"study_hours": np.nan}, {"attendance": np.nan, "branch": None}, {})
    df, report = clean_dataset(raw)
    assert len(df) == 3
    assert df["study_hours"].isna().sum() == 1 and df["attendance"].isna().sum() == 1
    assert df.loc[1, "branch"] == UNKNOWN
    assert report["numeric_rules"]["study_hours"]["originally_missing"] == 1
    assert report["numeric_rules"]["study_hours"]["missing_after_cleaning"] == 1
    assert report["branch_missing_to_unknown"] == 1


def test_missing_after_cleaning_counts_original_plus_removed():
    raw = make({"study_hours": np.nan}, {"study_hours": 25.0}, {})
    _, report = clean_dataset(raw)
    rule = report["numeric_rules"]["study_hours"]
    assert (rule["originally_missing"], rule["values_set_to_missing"], rule["missing_after_cleaning"]) == (1, 1, 2)


def test_exact_duplicate_rows_are_removed_and_counted():
    raw = make({}, {})
    raw = pd.concat([raw, raw.iloc[[0]]], ignore_index=True)
    df, report = clean_dataset(raw)
    assert len(df) == 2 and report["exact_duplicate_rows_removed"] == 1


def test_different_students_sharing_all_values_are_kept():
    raw = make({}, {})
    df, report = clean_dataset(raw)
    assert len(df) == 2
    assert report["exact_duplicate_rows_removed"] == 0 and report["rows_sharing_all_values_but_kept"] == 1


@pytest.mark.parametrize(
    "change",
    [{"gender": "Unknown"}, {"extracurricular": "Maybe"}, {"placement_status": "Pending"}, {"branch": "CSE"}],
)
def test_unrecognised_branch_becomes_unknown_but_bad_gender_or_target_raises(change):
    raw = make(change)
    if "branch" in change:
        assert clean_dataset(raw)[0].loc[0, "branch"] == "CSE"
        return
    with pytest.raises(ValueError):
        clean_dataset(raw)


def test_unrecognised_and_missing_branches_become_unknown():
    df, report = clean_dataset(make({"branch": "  cse "}, {"branch": "Law"}, {"branch": None}))
    assert df["branch"].tolist() == ["CSE", UNKNOWN, UNKNOWN]
    assert report["branch_missing_to_unknown"] == 1 and report["branch_unrecognised_to_unknown"] == 1


def test_real_dataset_cleaning_matches_the_documented_counts():
    df, report = load_dataset_with_report(DATA)
    assert report["rows_raw"] == 10000
    assert report["exact_duplicate_rows_removed"] == 50
    assert report["rows_kept"] == len(df) == 9950
    assert report["rows_sharing_all_values_but_kept"] == 0
    assert report["values_set_to_missing_total"] == 21
    assert report["records_with_any_out_of_range_value"] == 21
    assert report["branch_missing_to_unknown"] == 99
    assert report["branch_unrecognised_to_unknown"] == 0
    assert report["target_labels_changed"] == 0
    for column, (low, high) in LIMITS.items():
        assert df[column].dropna().between(low, high).all(), column


def test_imputation_inside_the_pipeline_uses_training_medians_not_test_rows():
    train = load_dataset(DATA).iloc[:100].copy()
    test = train.iloc[:10].copy()
    train["study_hours"] = 4.0
    train.loc[train.index[0], "study_hours"] = np.nan
    test["study_hours"] = np.nan

    pipe = build_preprocessor(True).fit(train[feature_columns(True)])
    assert pipe.named_transformers_["num"].named_steps["impute"].statistics_[0] == 4.0

    train_giant = train.copy()
    test_giant = test.copy()
    test_giant["study_hours"] = 1000.0
    pipe2 = build_preprocessor(True).fit(train_giant[feature_columns(True)])
    assert pipe2.named_transformers_["num"].named_steps["impute"].statistics_[0] == 4.0

    assert build_preprocessor(True).transformers[0][2] == NUMERIC_FULL
    sample = pd.DataFrame([{**{c: 1.0 for c in NUMERIC_FULL}, "extracurricular": 1, "branch": "CSE"}])
    assert build_preprocessor(True).fit_transform(sample).shape[1] == 7 + 1 + 7
    assert build_preprocessor(False).fit_transform(sample[feature_columns(False)]).shape[1] == 6 + 1 + 7


def test_served_models_accept_missing_values():
    row = {
        "study_hours": np.nan, "attendance": 80.0, "sleep_hours": np.nan, "internet_usage": 4.0,
        "assignments_completed": 12.0, "previous_score": np.nan, "extracurricular": 1,
        "branch": "CSE", "exam_score": 70.0,
    }
    for variant, include_exam in (("full", True), ("early", False)):
        frame = pd.DataFrame([row])[feature_columns(include_exam)]
        p = service.app.state.runtime.models[variant].predict_proba(frame)[0, 1]
        assert 0.0 <= p <= 1.0


def _bounds(schema: dict) -> tuple:
    if "anyOf" in schema:
        schema = next(s for s in schema["anyOf"] if s.get("type") != "null")
    return schema.get("minimum"), schema.get("maximum")


def test_api_rejects_exactly_the_ranges_training_treats_as_out_of_range():
    props = service.app.openapi()["components"]["schemas"]["StudentData"]["properties"]
    for column, (low, high) in LIMITS.items():
        assert _bounds(props[column]) == (low, high), column


def test_synthetic_disclosure_is_recorded_everywhere_it_is_promised():
    meta = service.app.state.runtime.metadata["data"]
    assert meta["source_verified"] is False and meta["disclosure"] == DATA_DISCLOSURE
    assert meta["cleaning"]["values_set_to_missing_total"] == 21
    sim_tsx = (REPO_ROOT / "frontend" / "src" / "components" / "predictor" / "PlacementSimulator.tsx").read_text(encoding="utf-8").lower()
    assert 'id="datanotice"' in sim_tsx and "synthetic" in sim_tsx
    assert "synthetic" in (REPO_ROOT / "README.md").read_text(encoding="utf-8").lower()
    for doc in ("DATASET_CARD.md", "FEATURE_TIMING.md", "DATA_CLEANING_POLICY.md", "MISSINGNESS_AND_REDUNDANCY.md"):
        assert (REPO_ROOT / "docs" / "reports" / doc).is_file(), doc
