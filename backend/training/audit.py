"""Training-only data audit: missingness, missing indicators and feature redundancy.

Every analysis here receives ONLY the training part of the project's single
train/test split (``split_train_test``), so decisions about the data never use
the held-out test rows. Nothing here changes how the served models are built;
it produces evidence and recommendations (docs/MISSINGNESS_AND_REDUNDANCY.md).

Run ``python data_audit.py`` to regenerate docs/data_audit_results.json.

Pre-specified decision rule for missing-value indicators (written before the
analysis was run): add indicators only if BOTH
  (a) some column's missingness is associated with the label at Holm-adjusted
      p < 0.05 on the training rows, AND
  (b) repeated-CV on the training rows shows a log-loss improvement with a
      corrected resampled-t p < 0.05 for at least one model family.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.model_selection import RepeatedStratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline

from app.ml.preprocessing import NUMERIC_BASE, NUMERIC_FULL, UNKNOWN, feature_columns, split_xy
from training.modeling import build_preprocessor, split_train_test

# Inputs the audit flagged as adding little conditional signal on this dataset.
CANDIDATE_REDUNDANT = ["study_hours", "attendance", "sleep_hours", "internet_usage"]


# --------------------------------------------------------------------------- data
def training_frame(df: pd.DataFrame, include_exam: bool = True, seed: int = 42):
    """Return (X_train, y_train) only. The test rows are never exposed to the audit."""
    X, y, _ = split_xy(df, include_exam)
    X_train, _X_test, y_train, _y_test = split_train_test(X, y, seed)
    return X_train, y_train


def missing_flags(X: pd.DataFrame) -> pd.DataFrame:
    """1 where a value is missing; branch counts as missing when it is UNKNOWN."""
    flags = {c: X[c].isna() for c in NUMERIC_FULL if c in X}
    if "branch" in X:
        flags["branch"] = X["branch"] == UNKNOWN
    return pd.DataFrame(flags).astype(int)


# ------------------------------------------------------------------------ stats
def holm(pvalues: list[float]) -> list[float]:
    """Holm step-down adjusted p-values."""
    order = np.argsort(pvalues)
    adjusted, running = [0.0] * len(pvalues), 0.0
    for rank, i in enumerate(order):
        running = max(running, (len(pvalues) - rank) * pvalues[i])
        adjusted[i] = min(1.0, running)
    return adjusted


def paired_difference(alt: np.ndarray, base: np.ndarray, n_train: int, n_test: int) -> dict:
    """Mean paired difference (alt - base) over CV folds with a corrected resampled t-test.

    Folds share training data, so the plain t-test is too optimistic. The
    Nadeau-Bengio correction inflates the variance by (1/k + n_test/n_train).
    Approximate, but far less misleading than the uncorrected test.
    """
    diff = np.asarray(alt) - np.asarray(base)
    k = len(diff)
    mean, var = float(diff.mean()), float(diff.var(ddof=1))
    se = float(np.sqrt((1 / k + n_test / n_train) * var))
    if se == 0:  # every fold identical: no spread to test against
        return {"mean": mean, "ci95": [mean, mean], "p": 0.0 if mean != 0 else 1.0, "folds": k}
    t = mean / se
    p = float(2 * stats.t.sf(abs(t), df=k - 1))
    half = float(stats.t.ppf(0.975, df=k - 1) * se)
    return {"mean": mean, "ci95": [mean - half, mean + half], "p": p, "folds": k}


def _cv(n_repeats: int, seed: int) -> RepeatedStratifiedKFold:
    return RepeatedStratifiedKFold(n_splits=5, n_repeats=n_repeats, random_state=seed)


def _fold_scores(pipe, X, y, cv) -> dict:
    out = cross_validate(pipe, X, y, cv=cv, scoring={"ll": "neg_log_loss", "auc": "roc_auc"}, n_jobs=1)
    return {"logloss": -out["test_ll"], "auc": out["test_auc"]}


def _model(name: str, seed: int):
    if name == "logistic_regression":
        return LogisticRegression(C=1, max_iter=2000)
    return GradientBoostingClassifier(random_state=seed, n_estimators=100, learning_rate=0.1, max_depth=2)


def _pipe(include_exam: bool, model: str, seed: int, **prep) -> Pipeline:
    return Pipeline([("prep", build_preprocessor(include_exam, **prep)), ("model", _model(model, seed))])


# -------------------------------------------------------------------- missingness
def missingness_summary(X: pd.DataFrame, y: pd.Series) -> dict:
    flags = missing_flags(X)
    rows = []
    for col in flags:
        m = flags[col].astype(bool)
        n_miss = int(m.sum())
        if n_miss == 0:
            rows.append({"column": col, "n_missing": 0})
            continue
        table = [[int(((y == 1) & m).sum()), int(((y == 0) & m).sum())],
                 [int(((y == 1) & ~m).sum()), int(((y == 0) & ~m).sum())]]
        rows.append({
            "column": col, "n_missing": n_miss, "share_missing": n_miss / len(X),
            "placed_rate_when_missing": float(y[m].mean()),
            "placed_rate_when_observed": float(y[~m].mean()),
            "fisher_p": float(stats.fisher_exact(table)[1]),
        })
    tested = [r for r in rows if r["n_missing"] > 0]
    for r, adj in zip(tested, holm([r["fisher_p"] for r in tested])):
        r["holm_p"] = adj
    # Co-missingness: do values go missing together more than chance?
    counts = flags.sum(axis=1).value_counts().sort_index()
    rates = flags.mean().to_numpy()
    expected = np.array([1.0])
    for q in rates:
        expected = np.convolve(expected, [1 - q, q])
    n_rows = len(flags)
    observed = [int(counts.get(k, 0)) for k in range(len(expected))]
    phi = flags.loc[:, flags.sum() > 0].corr().to_numpy().copy()
    np.fill_diagonal(phi, 0)
    return {
        "columns": rows,
        "rows_with_k_missing": {
            "observed": observed,
            "expected_if_independent": [float(e * n_rows) for e in expected],
        },
        "max_abs_pairwise_phi": float(np.nanmax(np.abs(phi))),
    }


def missingness_predictability(X: pd.DataFrame, min_missing: int = 30, seed: int = 42) -> list[dict]:
    """Can missingness in one column be predicted from the OTHER inputs? (AUC ~0.5 = no.)"""
    flags = missing_flags(X)
    out = []
    for col in flags:
        if flags[col].sum() < min_missing:
            continue
        pipe = Pipeline([("prep", build_preprocessor(True, drop=(col,))),
                         ("model", LogisticRegression(max_iter=2000))])
        cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=3, random_state=seed)
        auc = cross_validate(pipe, X, flags[col], cv=cv, scoring="roc_auc")["test_score"]
        out.append({"column": col, "cv_auc_mean": float(auc.mean()), "cv_auc_sd": float(auc.std(ddof=1))})
    return out


def indicator_validation(X: pd.DataFrame, y: pd.Series, include_exam: bool, seed: int = 42,
                         n_repeats: int = 3) -> list[dict]:
    """Does adding missing-value indicator columns improve held-out log loss (training CV only)?"""
    cv, rows = _cv(n_repeats, seed), []
    Xv = X[feature_columns(include_exam)]
    n_train, n_test = int(len(Xv) * 0.8), int(len(Xv) * 0.2)
    for model in ("logistic_regression", "gradient_boosting"):
        base = _fold_scores(_pipe(include_exam, model, seed), Xv, y, cv)
        with_ind = _fold_scores(_pipe(include_exam, model, seed, add_missing_indicator=True), Xv, y, cv)
        rows.append({
            "variant": "full" if include_exam else "early", "model": model,
            "logloss_without_indicators": float(base["logloss"].mean()),
            "logloss_with_indicators": float(with_ind["logloss"].mean()),
            # negative = indicators improve (lower log loss)
            "delta_logloss_with_minus_without": paired_difference(
                with_ind["logloss"], base["logloss"], n_train, n_test),
            "delta_auc_with_minus_without": paired_difference(with_ind["auc"], base["auc"], n_train, n_test),
        })
    return rows


# --------------------------------------------------------------------- redundancy
def _complete_cases(X: pd.DataFrame, y: pd.Series, include_exam: bool):
    cols = feature_columns(include_exam)
    ok = X[cols].notna().all(axis=1)
    return X.loc[ok, cols], y.loc[ok]


def _design(Xc: pd.DataFrame, include_exam: bool) -> pd.DataFrame:
    numeric = NUMERIC_FULL if include_exam else NUMERIC_BASE
    Z = (Xc[numeric] - Xc[numeric].mean()) / Xc[numeric].std()
    Z["extracurricular"] = Xc["extracurricular"].astype(float)
    dummies = pd.get_dummies(Xc["branch"], prefix="branch", drop_first=True).astype(float)
    return pd.concat([Z, dummies], axis=1)


def _deviance(Z: pd.DataFrame, y: pd.Series) -> float:
    model = LogisticRegression(C=1e6, max_iter=5000).fit(Z, y)
    return float(2 * len(y) * log_loss(y, model.predict_proba(Z)[:, 1]))


def drop_one_tests(X: pd.DataFrame, y: pd.Series, include_exam: bool, n_boot: int = 300,
                   seed: int = 42) -> dict:
    """Complete-case likelihood-ratio tests, effect sizes and bootstrap CIs (training rows only)."""
    Xc, yc = _complete_cases(X, y, include_exam)
    Z = _design(Xc, include_exam)
    full_dev = _deviance(Z, yc)
    branch_cols = [c for c in Z if c.startswith("branch_")]
    tests = []
    numeric = NUMERIC_FULL if include_exam else NUMERIC_BASE
    for name, cols in [*[(c, [c]) for c in numeric], ("extracurricular", ["extracurricular"]),
                       ("branch", branch_cols)]:
        stat = _deviance(Z.drop(columns=cols), yc) - full_dev
        tests.append({"feature": name, "df": len(cols), "lrt_chi2": stat, "p": float(stats.chi2.sf(stat, len(cols)))})
    for t, adj in zip(tests, holm([t["p"] for t in tests])):
        t["holm_p"] = adj
    group = [c for c in CANDIDATE_REDUNDANT]
    g_stat = _deviance(Z.drop(columns=group), yc) - full_dev
    # Effect sizes: log-odds per +1 SD, with bootstrap percentile CI.
    rng = np.random.default_rng(seed)
    full_fit = LogisticRegression(C=1e6, max_iter=5000).fit(Z, yc)
    index = {c: i for i, c in enumerate(Z.columns)}
    boots = {c: [] for c in CANDIDATE_REDUNDANT}
    for _ in range(n_boot):
        pick = rng.integers(0, len(Z), len(Z))
        coef = LogisticRegression(C=1e6, max_iter=5000).fit(Z.iloc[pick], yc.iloc[pick]).coef_[0]
        for c in boots:
            boots[c].append(coef[index[c]])
    effects = []
    for c in CANDIDATE_REDUNDANT:
        lo, hi = np.percentile(boots[c], [2.5, 97.5])
        effects.append({
            "feature": c, "log_odds_per_sd": float(full_fit.coef_[0][index[c]]),
            "ci95": [float(lo), float(hi)],
            "odds_ratio_per_sd_ci95": [float(np.exp(lo)), float(np.exp(hi))],
            "marginal_corr_with_label": float(np.corrcoef(Xc[c], yc)[0, 1]),
        })
    return {
        "complete_case_rows": int(len(Xc)), "tests": tests,
        "group_of_four": {"features": group, "df": len(group), "lrt_chi2": g_stat,
                          "p": float(stats.chi2.sf(g_stat, len(group)))},
        "effects_of_candidates": effects,
    }


def vif_table(X: pd.DataFrame, include_exam: bool) -> list[dict]:
    """Variance inflation factors among the numeric inputs (median-imputed training rows)."""
    numeric = NUMERIC_FULL if include_exam else NUMERIC_BASE
    A = X[numeric].fillna(X[numeric].median())
    A = (A - A.mean()) / A.std()
    out = []
    for c in numeric:
        others = np.column_stack([np.ones(len(A)), A.drop(columns=c).to_numpy()])
        beta, *_ = np.linalg.lstsq(others, A[c].to_numpy(), rcond=None)
        resid = A[c].to_numpy() - others @ beta
        r2 = 1 - resid.var() / A[c].to_numpy().var()
        out.append({"feature": c, "vif": float(1 / (1 - r2))})
    return out


def ablation_study(X: pd.DataFrame, y: pd.Series, include_exam: bool, seed: int = 42,
                   n_repeats: int = 3) -> list[dict]:
    """Held-out (CV) log loss / AUC when candidate inputs are dropped, training rows only."""
    cv, rows = _cv(n_repeats, seed), []
    Xv = X[feature_columns(include_exam)]
    n_train, n_test = int(len(Xv) * 0.8), int(len(Xv) * 0.2)
    plans = {
        "logistic_regression": [(c,) for c in CANDIDATE_REDUNDANT] + [tuple(CANDIDATE_REDUNDANT)],
        "gradient_boosting": [tuple(CANDIDATE_REDUNDANT)],
    }
    for model, drops in plans.items():
        base = _fold_scores(_pipe(include_exam, model, seed), Xv, y, cv)
        for drop in drops:
            alt = _fold_scores(_pipe(include_exam, model, seed, drop=drop), Xv, y, cv)
            rows.append({
                "variant": "full" if include_exam else "early", "model": model, "dropped": list(drop),
                "logloss_all_inputs": float(base["logloss"].mean()),
                "logloss_after_drop": float(alt["logloss"].mean()),
                # positive = dropping makes held-out log loss worse
                "delta_logloss_drop_minus_all": paired_difference(alt["logloss"], base["logloss"], n_train, n_test),
                "delta_auc_drop_minus_all": paired_difference(alt["auc"], base["auc"], n_train, n_test),
            })
    return rows


# ------------------------------------------------------------------------ driver
def run_audit(df: pd.DataFrame, seed: int = 42, n_repeats: int = 3, n_boot: int = 300) -> dict:
    """Run the full audit on training rows only and return a JSON-serialisable dict."""
    X_full, y_full = training_frame(df, True, seed)
    X_early, y_early = training_frame(df, False, seed)
    return {
        "scope": {
            "uses_test_rows": False, "seed": seed, "cv": f"5-fold x {n_repeats} repeats on training rows",
            "n_train": int(len(X_full)), "placed_rate_train": float(y_full.mean()),
            "note": "Corrected resampled t-test (Nadeau-Bengio); approximate. Absence of a detectable "
                    "effect is not proof of no effect.",
        },
        "missingness": missingness_summary(X_full, y_full),
        "missingness_predictable_from_other_inputs": missingness_predictability(X_full, seed=seed),
        "missing_indicator_validation": [
            *indicator_validation(X_full, y_full, True, seed, n_repeats),
            *indicator_validation(X_early, y_early, False, seed, n_repeats),
        ],
        "redundancy": {
            "full": drop_one_tests(X_full, y_full, True, n_boot, seed),
            "early": drop_one_tests(X_early, y_early, False, n_boot, seed),
            "vif_full": vif_table(X_full, True),
            "vif_early": vif_table(X_early, False),
            "ablation": [
                *ablation_study(X_full, y_full, True, seed, n_repeats),
                *ablation_study(X_early, y_early, False, seed, n_repeats),
            ],
        },
    }
