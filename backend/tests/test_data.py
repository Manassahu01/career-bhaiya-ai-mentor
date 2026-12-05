import pandas as pd

from app.ml.preprocessing import BRANCHES, LIMITS, UNKNOWN, clean_branch, feature_columns, load_dataset
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA = REPO_ROOT / "data" / "student_performance_dataset.csv"


def test_branch_cleaning_handles_case_spaces_and_unknowns():
    cleaned = clean_branch(pd.Series([" cse ", "Mechanical", "IT", "Law", None]))
    assert list(cleaned) == ["CSE", "MECHANICAL", "IT", UNKNOWN, UNKNOWN]


def test_dataset_is_clean():
    df = load_dataset(DATA)
    assert not df.duplicated().any()
    assert set(df["branch"]) <= {*BRANCHES, UNKNOWN}
    assert set(df["gender"]) == {"Female", "Male"}
    assert set(df["placed"]) == {0, 1}
    for column, (low, high) in LIMITS.items():
        assert df[column].dropna().between(low, high).all(), column


def test_gender_is_never_a_model_feature():
    assert "gender" not in feature_columns(True)
    assert "gender" not in feature_columns(False)
    assert "exam_score" not in feature_columns(False)
