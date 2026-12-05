"""Loading and cleaning the student dataset.

Shared by training, offline audits, tests, and serving preprocessing so a student
record is always cleaned in exactly one way.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

DATA_DISCLOSURE = (
    "Demo project on a dataset that appears to be synthetic. Its origin, licence and "
    "label definition are unverified, so results do not describe real students or "
    "real placement outcomes."
)

BRANCHES = ["CIVIL", "COMMERCE", "CSE", "ECE", "IT", "MECHANICAL"]
UNKNOWN = "UNKNOWN"

NUMERIC_BASE = [
    "study_hours",
    "attendance",
    "sleep_hours",
    "internet_usage",
    "assignments_completed",
    "previous_score",
]
NUMERIC_FULL = [*NUMERIC_BASE, "exam_score"]
BINARY = ["extracurricular"]
CATEGORICAL = ["branch"]

# Documented plausible ranges (inclusive). Training sets values outside them to missing; the API rejects them.
LIMITS = {
    "study_hours": (0, 12),
    "attendance": (0, 100),
    "sleep_hours": (3, 12),
    "internet_usage": (0, 12),
    "assignments_completed": (0, 20),
    "previous_score": (0, 100),
    "exam_score": (0, 100),
}

LABELS = {
    "study_hours": "Study time",
    "attendance": "Attendance",
    "sleep_hours": "Sleep",
    "internet_usage": "Internet use",
    "assignments_completed": "Assignments completed",
    "previous_score": "Previous score",
    "exam_score": "Exam score",
    "extracurricular": "Extracurricular activities",
    "branch": "Branch",
}
UNITS = {
    "study_hours": " h/day",
    "attendance": "%",
    "sleep_hours": " h/day",
    "internet_usage": " h/day",
    "assignments_completed": " of 20",
    "previous_score": "%",
    "exam_score": "%",
}

REQUIRED_COLUMNS = {
    "student_id", "gender", "branch", *NUMERIC_FULL, "extracurricular", "placement_status",
}


def feature_columns(include_exam: bool = True) -> list[str]:
    """Raw input columns the model expects, in a fixed order."""
    numeric = NUMERIC_FULL if include_exam else NUMERIC_BASE
    return [*numeric, *BINARY, *CATEGORICAL]


def clean_branch(values: pd.Series) -> pd.Series:
    """Trim, upper-case and map anything unexpected (or missing) to UNKNOWN."""
    cleaned = values.astype("string").str.strip().str.upper()
    return cleaned.where(cleaned.isin(BRANCHES), UNKNOWN).fillna(UNKNOWN).astype(object)


def clean_branch_value(value: str | None) -> str:
    """Normalize a single branch input for inference."""
    return clean_branch(pd.Series([value])).iloc[0]


def clean_dataset(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Clean a raw frame and return ``(clean_frame, report)``."""
    missing = REQUIRED_COLUMNS.difference(raw.columns)
    if missing:
        raise ValueError(f"Dataset is missing required columns: {', '.join(sorted(missing))}")

    n_raw = len(raw)
    df = raw.drop_duplicates().drop(columns="student_id").copy()
    report: dict = {
        "rows_raw": int(n_raw),
        "rows_kept": int(len(df)),
        "exact_duplicate_rows_removed": int(n_raw - len(df)),
        "rows_sharing_all_values_but_kept": int(df.duplicated().sum()),
        "target_labels_changed": 0,
    }

    def _map(column: str, mapping: dict[str, int]) -> pd.Series:
        mapped = df[column].astype("string").str.strip().str.lower().map(mapping)
        if mapped.isna().any():
            raise ValueError(f"Dataset contains an unsupported or missing {column} value")
        return mapped.astype(int)

    report["gender_distinct_spellings"] = int(df["gender"].nunique())
    df["gender"] = _map("gender", {"female": 0, "f": 0, "male": 1, "m": 1}).map({0: "Female", 1: "Male"})
    df["extracurricular"] = _map("extracurricular", {"no": 0, "yes": 1})
    df["placed"] = _map("placement_status", {"not placed": 0, "placed": 1})

    branch_missing = int(df["branch"].isna().sum())
    report["branch_distinct_spellings"] = int(df["branch"].nunique())
    df["branch"] = clean_branch(df["branch"])
    unknown = int((df["branch"] == UNKNOWN).sum())
    report["branch_missing_to_unknown"] = branch_missing
    report["branch_unrecognised_to_unknown"] = unknown - branch_missing

    numeric_rules, any_out = {}, pd.Series(False, index=df.index)
    for column, (low, high) in LIMITS.items():
        original_missing = int(df[column].isna().sum())
        numeric = pd.to_numeric(df[column], errors="coerce")
        non_numeric = int((numeric.isna() & df[column].notna()).sum())
        out = (numeric < low) | (numeric > high)
        any_out |= out
        observed = numeric.dropna()
        numeric_rules[column] = {
            "plausible_range_inclusive": [low, high],
            "below_range": int((numeric < low).sum()),
            "above_range": int((numeric > high).sum()),
            "values_set_to_missing": int(out.sum()) + non_numeric,
            "non_numeric_set_to_missing": non_numeric,
            "originally_missing": original_missing,
            "missing_after_cleaning": original_missing + int(out.sum()) + non_numeric,
            "observed_min": None if observed.empty else float(observed.min()),
            "observed_max": None if observed.empty else float(observed.max()),
            "out_of_range_values": sorted(float(v) for v in numeric[out]),
            "values_at_range_boundary_kept": int(((numeric == low) | (numeric == high)).sum()),
        }
        df[column] = numeric.mask(out)
    report["numeric_rules"] = numeric_rules
    report["records_with_any_out_of_range_value"] = int(any_out.sum())
    report["values_set_to_missing_total"] = int(sum(r["values_set_to_missing"] for r in numeric_rules.values()))

    return df.drop(columns="placement_status").reset_index(drop=True), report


def load_dataset_with_report(path: str | Path) -> tuple[pd.DataFrame, dict]:
    """Read the CSV and return ``(clean_frame, cleaning_report)``."""
    return clean_dataset(pd.read_csv(path))


def load_dataset(path: str | Path) -> pd.DataFrame:
    """Read the CSV and return a clean frame."""
    return load_dataset_with_report(path)[0]


def split_xy(df: pd.DataFrame, include_exam: bool = True):
    """Return features, target and the audit columns (gender, branch)."""
    return df[feature_columns(include_exam)], df["placed"], df[["gender", "branch"]]
