"""Training pipelines, train/test splitting, candidate models, and reference baseline computation."""

from __future__ import annotations

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from app.ml.preprocessing import BINARY, BRANCHES, CATEGORICAL, LABELS, NUMERIC_BASE, NUMERIC_FULL, UNKNOWN

TEST_SIZE = 0.2


def split_train_test(X, y, seed: int = 42):
    """Single stratified train/test split shared across training, notebook, and audits."""
    return train_test_split(X, y, test_size=TEST_SIZE, random_state=seed, stratify=y)


def build_preprocessor(
    include_exam: bool = True,
    drop: tuple = (),
    add_missing_indicator: bool = False,
) -> ColumnTransformer:
    """Impute, scale, and encode inside the pipeline so nothing leaks from the test set."""
    numeric = [c for c in (NUMERIC_FULL if include_exam else NUMERIC_BASE) if c not in drop]
    binary = [c for c in BINARY if c not in drop]
    categorical = [c for c in CATEGORICAL if c not in drop]
    return ColumnTransformer(
        [
            (
                "num",
                Pipeline([
                    ("impute", SimpleImputer(strategy="median", add_indicator=add_missing_indicator)),
                    ("scale", StandardScaler()),
                ]),
                numeric,
            ),
            ("bin", SimpleImputer(strategy="most_frequent"), binary),
            ("cat", OneHotEncoder(categories=[[*BRANCHES, UNKNOWN]], handle_unknown="ignore"), categorical),
        ]
    )


def candidate_models(seed: int = 42) -> dict:
    """Four candidate model families with equal-budget hyper-parameter search spaces."""
    return {
        "Logistic Regression": (
            LogisticRegression(max_iter=2000),
            {"model__C": [0.003, 0.01, 0.03, 0.1, 0.3, 1, 3, 10]},
        ),
        "Decision Tree": (
            DecisionTreeClassifier(random_state=seed),
            {
                "model__max_depth": [3, 4, 5, 6, 8, 10],
                "model__min_samples_leaf": [1, 5, 10, 20, 40],
                "model__criterion": ["gini", "entropy"],
            },
        ),
        "Random Forest": (
            RandomForestClassifier(n_estimators=100, random_state=seed, n_jobs=1),
            {
                "model__max_depth": [4, 6, 8, 12, None],
                "model__min_samples_leaf": [1, 3, 5, 10],
                "model__max_features": ["sqrt", 0.5],
            },
        ),
        "Gradient Boosting": (
            GradientBoostingClassifier(random_state=seed),
            {
                "model__n_estimators": [100, 200, 300],
                "model__learning_rate": [0.03, 0.05, 0.1],
                "model__max_depth": [2, 3, 4],
                "model__subsample": [1.0, 0.8],
            },
        ),
    }


def baseline_student(X_train: pd.DataFrame) -> dict:
    """Compute the synthetic reference student profile from training rows only."""
    base = {c: float(X_train[c].median()) for c in X_train.columns if c in NUMERIC_FULL}
    base["extracurricular"] = int(X_train["extracurricular"].mode()[0])
    base["branch"] = str(X_train["branch"].mode()[0])
    return base


__all__ = [
    "LABELS",
    "TEST_SIZE",
    "baseline_student",
    "build_preprocessor",
    "candidate_models",
    "split_train_test",
]
