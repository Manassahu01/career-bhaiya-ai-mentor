"""Offline fairness audit, branch-proxy review and explanation review.

Everything here is OFFLINE analysis of the saved models. Gender is used only to
slice results; it is never a model input (see ``placement.data.feature_columns``)
and nothing in this module is imported by the serving code (``app.py``).

All findings describe a synthetic-looking demo dataset of unverified origin.
They are not evidence about the fairness of any real selection process.

Statistical choices (documented in docs/FAIRNESS_AUDIT.md)
* Proportions (rates) get 95% **Wilson score intervals**: they behave well for small
  counts and for rates near 0 or 1, unlike the normal approximation.
* Differences between two groups' rates use **Newcombe's hybrid score interval**
  (built from the two Wilson intervals), valid for independent groups.
* Groups are flagged by the smallest relevant denominator: below 30 the estimate is
  "too small" to interpret; 30-99 "small" (interpret with caution); 100 or more
  "adequate". The cut-offs are conventions, not tests.
* Many comparisons are made; intervals are NOT adjusted for multiplicity, so a few
  intervals excluding zero are expected by chance. The report counts them.
"""

from __future__ import annotations

import itertools
import zlib
from math import factorial, sqrt

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.base import clone
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import RepeatedStratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline

from training.audit import paired_difference
from app.ml.preprocessing import BRANCHES, NUMERIC_FULL, feature_columns
from app.ml.thresholds import decide
from training.evaluation import EvalConfig, ece_under_perfect_calibration, expected_calibration_error, oof_probabilities
from app.ml.explanations import explain_prediction_detail
from app.ml.preprocessing import LABELS
from training.modeling import build_preprocessor

Z95 = 1.959963984540054
TOO_SMALL, SMALL = 30, 100          # denominators: below 30 "too_small", below 100 "small"
MIN_N_FOR_ECE = 200                 # equal-frequency ECE with 5 bins needs ~40 rows per bin
CITL_BOOT = 1000

DISCLOSURE = ("Synthetic-looking demo data of unverified origin. These are properties of one file and of this model on it; "
              "they are not evidence about the fairness of any real selection process.")


# ------------------------------------------------------------------- intervals
def wilson_interval(k: int, n: int, z: float = Z95):
    """Wilson score interval for a binomial proportion k/n (None when n == 0)."""
    if n <= 0:
        return None
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return [max(0.0, centre - half), min(1.0, centre + half)]


def status_for(n: int) -> str:
    return "too_small" if n < TOO_SMALL else "small" if n < SMALL else "adequate"


def proportion(k: int, n: int) -> dict:
    """A rate with its denominator, Wilson interval and stability flag."""
    k, n = int(k), int(n)
    return {"k": k, "n": n, "estimate": (k / n) if n else None, "ci95": wilson_interval(k, n), "status": status_for(n)}


def newcombe_difference(k1: int, n1: int, k2: int, n2: int) -> dict | None:
    """p1 - p2 with Newcombe's hybrid score 95% interval (method 10); None if a group is empty."""
    if n1 <= 0 or n2 <= 0:
        return None
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson_interval(k1, n1)
    l2, u2 = wilson_interval(k2, n2)
    d = p1 - p2
    lo = d - sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    hi = d + sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return {"difference": d, "ci95": [lo, hi], "excludes_zero": bool(lo > 0 or hi < 0),
            "reliable": bool(min(n1, n2) >= TOO_SMALL), "n_a": int(n1), "n_b": int(n2)}


# ---------------------------------------------------------------- group metrics
def _counts(y: np.ndarray, pred: np.ndarray) -> dict:
    return {"tp": int(((y == 1) & (pred == 1)).sum()), "fp": int(((y == 0) & (pred == 1)).sum()),
            "fn": int(((y == 1) & (pred == 0)).sum()), "tn": int(((y == 0) & (pred == 0)).sum())}


# (numerator, denominator) of each compared rate, from confusion counts
RATE_DEFINITIONS = {
    "actual_placed_rate": lambda c, N: (c["tp"] + c["fn"], N),
    "selection_rate": lambda c, N: (c["tp"] + c["fp"], N),
    "true_positive_rate": lambda c, N: (c["tp"], c["tp"] + c["fn"]),
    "false_positive_rate": lambda c, N: (c["fp"], c["fp"] + c["tn"]),
    "precision": lambda c, N: (c["tp"], c["tp"] + c["fp"]),
    "accuracy": lambda c, N: (c["tp"] + c["tn"], N),
}
EXTRA_RATES = {
    "false_negative_rate": lambda c, N: (c["fn"], c["tp"] + c["fn"]),
    "specificity": lambda c, N: (c["tn"], c["tn"] + c["fp"]),
    "npv": lambda c, N: (c["tn"], c["tn"] + c["fn"]),
}


def _calibration(y: np.ndarray, p: np.ndarray, name: str, seed: int, ece_bins: int = 5) -> dict:
    """Group calibration: mean predicted vs observed rate (calibration-in-the-large), Brier, and ECE
    only when the group is large enough for it to mean something."""
    n = len(y)
    out = {"mean_predicted": float(p.mean()), "observed_rate": float(y.mean()),
           "brier": float(np.mean((y - p) ** 2)), "status": status_for(n)}
    diff = float(y.mean() - p.mean())
    if n >= TOO_SMALL:
        rng = np.random.default_rng(seed + zlib.crc32(name.encode()))
        idx = rng.integers(0, n, size=(CITL_BOOT, n))
        boot = y[idx].mean(axis=1) - p[idx].mean(axis=1)
        out["observed_minus_predicted"] = {"estimate": diff, "ci95": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]}
    else:
        out["observed_minus_predicted"] = {"estimate": diff, "ci95": None}
    if n >= MIN_N_FOR_ECE:
        null = ece_under_perfect_calibration(p, ece_bins, 200, seed)
        out["ece"] = {"reported": True, "estimate": expected_calibration_error(y, p, ece_bins), "bins": ece_bins,
                      "chance_level_mean": null["mean"], "chance_level_p95": null["p95"]}
    else:
        out["ece"] = {"reported": False, "reason": f"group has fewer than {MIN_N_FOR_ECE} students; ECE would mostly measure noise"}
    return out


def group_metrics(y: np.ndarray, pred: np.ndarray, proba: np.ndarray, name: str, seed: int = 42) -> dict:
    c = _counts(y, pred)
    N = len(y)
    positives, negatives = c["tp"] + c["fn"], c["tn"] + c["fp"]
    metrics = {k: proportion(*f(c, N)) for k, f in {**RATE_DEFINITIONS, **EXTRA_RATES}.items()}
    return {"group": name, "n": N, "positives": positives, "negatives": negatives, "counts": c,
            "status": status_for(min(N, positives, negatives)), **metrics,
            "calibration": _calibration(np.asarray(y, dtype=float), np.asarray(proba, dtype=float), name, seed)}


def audit_dimension(y, proba, threshold: float, groups, dimension: str, seed: int = 42, pairwise: bool = False) -> dict:
    """Per-group metrics plus group-vs-rest (or pairwise) differences for one grouping variable."""
    y = np.asarray(y).astype(int)
    proba = np.asarray(proba, dtype=float)
    groups = np.asarray(groups).astype(str)
    pred = decide(proba, threshold)
    names = sorted(set(groups))
    rows = {g: group_metrics(y[groups == g], pred[groups == g], proba[groups == g], g, seed) for g in names}
    overall_c, N = _counts(y, pred), len(y)
    comparisons = []

    def compare(label_a, c_a, n_a, label_b, c_b, n_b):
        for metric, f in RATE_DEFINITIONS.items():
            ka, da = f(c_a, n_a)
            kb, db = f(c_b, n_b)
            d = newcombe_difference(ka, da, kb, db)
            if d:
                comparisons.append({"dimension": dimension, "group": label_a, "versus": label_b, "metric": metric, **d})

    if pairwise:
        for a, b in itertools.combinations(names, 2):
            compare(a, rows[a]["counts"], rows[a]["n"], b, rows[b]["counts"], rows[b]["n"])
    else:
        for g in names:
            rest = {k: overall_c[k] - rows[g]["counts"][k] for k in overall_c}
            compare(g, rows[g]["counts"], rows[g]["n"], "all other students", rest, N - rows[g]["n"])
    reliable = [c for c in comparisons if c["reliable"]]
    return {
        "dimension": dimension, "groups": [rows[g] for g in names], "comparisons": comparisons,
        "multiplicity": {
            "reliable_comparisons": len(reliable),
            "intervals_excluding_zero": sum(c["excludes_zero"] for c in reliable),
            "expected_by_chance_if_no_real_differences": round(0.05 * len(reliable), 1),
            "note": "Intervals are not adjusted for multiplicity; some excluding zero are expected by chance alone.",
        },
    }


def audit_evidence(y, proba, threshold: float, audit: pd.DataFrame, label: str, source: str, seed: int = 42) -> dict:
    y = np.asarray(y).astype(int)
    pred = decide(proba, threshold)
    c = _counts(y, pred)
    return {
        "label": label, "source": source, "n": int(len(y)), "threshold": float(threshold),
        "overall": {"accuracy": proportion(c["tp"] + c["tn"], len(y)), "selection_rate": proportion(c["tp"] + c["fp"], len(y)),
                    "actual_placed_rate": proportion(c["tp"] + c["fn"], len(y)),
                    "calibration": _calibration(y.astype(float), np.asarray(proba, dtype=float), "overall", seed)},
        "gender": audit_dimension(y, proba, threshold, audit["gender"], "gender", seed, pairwise=True),
        "branch": audit_dimension(y, proba, threshold, audit["branch"], "branch", seed),
    }


# ------------------------------------------------------------ branch-as-proxy review
def _base_pipeline(model):
    return model if hasattr(model, "named_steps") else getattr(model, "estimator", model)


def _spread(audit_block: dict, metric: str, min_n: int = SMALL) -> dict:
    """Range of a rate across branches that are large enough to compare (UNKNOWN is normally excluded)."""
    vals = [(g["group"], g[metric]["estimate"]) for g in audit_block["groups"]
            if g[metric]["estimate"] is not None and g[metric]["n"] >= min_n and g["n"] >= min_n]
    if len(vals) < 2:
        return {"range": None, "groups_compared": [v[0] for v in vals]}
    lo, hi = min(vals, key=lambda v: v[1]), max(vals, key=lambda v: v[1])
    return {"range": float(hi[1] - lo[1]), "highest": hi[0], "lowest": lo[0], "groups_compared": [v[0] for v in vals]}


def branch_review(model, X_train, y_train, X_test, audit_all: pd.DataFrame, audit_train: pd.DataFrame, include_exam: bool,
                  threshold: float, cfg: EvalConfig | None = None) -> dict:
    """Evidence about branch as a potential proxy. Decisions use training rows only; the test rows
    are used only to describe the deployed model."""
    cfg = cfg or EvalConfig()
    base = _base_pipeline(model)
    estimator = base.named_steps["model"]
    cols = feature_columns(include_exam)
    Xv = X_train[cols]
    n = len(y_train)

    # (1) what does branch add? repeated-CV ablation on training rows
    cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=cfg.ablation_repeats, random_state=cfg.seed)

    def folds(drop):
        pipe = Pipeline([("prep", build_preprocessor(include_exam, drop=drop)), ("model", clone(estimator))])
        out = cross_validate(pipe, Xv, y_train, cv=cv, n_jobs=1, scoring={"ll": "neg_log_loss", "auc": "roc_auc"})
        return -out["test_ll"], out["test_auc"]

    ll_all, auc_all = folds(())
    ll_no, auc_no = folds(("branch",))
    ablation = {"folds": cv.get_n_splits(), "log_loss_with_branch": float(ll_all.mean()), "log_loss_without_branch": float(ll_no.mean()),
                "roc_auc_with_branch": float(auc_all.mean()), "roc_auc_without_branch": float(auc_no.mean()),
                "delta_log_loss_without_minus_with": paired_difference(ll_no, ll_all, int(n * .8), int(n * .2)),
                "delta_roc_auc_without_minus_with": paired_difference(auc_no, auc_all, int(n * .8), int(n * .2))}

    # (2) do group-level results change without branch? out-of-fold predictions on the training rows
    no_branch = Pipeline([("prep", build_preprocessor(include_exam, drop=("branch",))), ("model", clone(estimator))])
    oof_with, _ = oof_probabilities(base, Xv, y_train, cfg)
    oof_without, _ = oof_probabilities(no_branch, Xv, y_train, cfg)
    y = np.asarray(y_train).astype(int)
    comparison = {}
    for label, p in (("with_branch", oof_with), ("without_branch", oof_without)):
        a = audit_evidence(y, p, threshold, audit_train, label, "training out-of-fold predictions")
        pred = decide(p, threshold)
        comparison[label] = {
            "accuracy": float((pred == y).mean()),
            "branch_spread": {m: _spread(a["branch"], m) for m in ("selection_rate", "true_positive_rate", "false_positive_rate", "accuracy")},
            "gender_gaps": {c["metric"]: {"difference": c["difference"], "ci95": c["ci95"]} for c in a["gender"]["comparisons"]
                            if c["metric"] in ("selection_rate", "true_positive_rate", "false_positive_rate")},
        }

    # (3) is branch a stand-in for gender in this data? (descriptive, all cleaned rows)
    table = pd.crosstab(audit_all["branch"], audit_all["gender"])
    chi2, p_chi, _, _ = stats.chi2_contingency(table)
    cramers_v = float(sqrt(chi2 / (table.values.sum() * (min(table.shape) - 1))))
    composition = [{"branch": b, "n": int(table.loc[b].sum()), "female": proportion(int(table.loc[b].get("Female", 0)), int(table.loc[b].sum()))}
                   for b in table.index]

    # (4) how much does the DEPLOYED model move when only branch is changed? (test rows, descriptive)
    Xt = X_test[cols].reset_index(drop=True)
    p0 = model.predict_proba(Xt)[:, 1]
    swaps = {}
    for b in BRANCHES:
        Xb = Xt.copy()
        Xb["branch"] = b
        swaps[b] = model.predict_proba(Xb)[:, 1]
    grid = np.column_stack([swaps[b] for b in BRANCHES])
    spread = (grid.max(axis=1) - grid.min(axis=1)) * 100
    sensitivity = {
        "mean_change_points_if_branch_set_to": {b: float((swaps[b] - p0).mean() * 100) for b in BRANCHES},
        "per_student_spread_points": {"mean": float(spread.mean()), "median": float(np.median(spread)), "p95": float(np.percentile(spread, 95)),
                                      "max": float(spread.max())},
        "students_whose_decision_flips_under_some_branch": float(np.mean([
            len(set(decide(grid[i], threshold))) > 1 for i in range(len(grid))])),
        "n_students": int(len(Xt)),
    }
    coefficients = None
    if isinstance(estimator, LogisticRegression):
        names = base.named_steps["prep"].get_feature_names_out()
        coef = dict(zip(names, base.named_steps["model"].coef_[0]))
        branch_coef = {n.split("branch_")[-1]: float(v) for n, v in coef.items() if "branch_" in n}
        coefficients = {"log_odds": branch_coef, "note": "One-hot coefficients; only differences between branches are meaningful."}
    return {
        "ablation_training_cv": ablation, "oof_comparison": comparison, "gender_composition": {"by_branch": composition,
        "chi_square_p": float(p_chi), "cramers_v": cramers_v, "rows": int(table.values.sum())},
        "deployed_model_sensitivity": sensitivity, "logistic_coefficients": coefficients,
        "base_rate_by_branch": [{"branch": b, "placed": proportion(int(((audit_train["branch"] == b) & (y == 1)).sum()), int((audit_train["branch"] == b).sum()))}
                                for b in sorted(audit_train["branch"].unique())],
    }


# -------------------------------------------------------------- explanation review
def exact_shapley(model, row: dict, baseline: dict, columns: list[str]) -> dict:
    """Exact Shapley values (probability units) of the model output for ONE row, against ONE reference
    student: every input is either the student's value or the reference value. Efficient
    (sums to p(row) - p(reference)) by construction. Not what the app serves; used for review only."""
    n = len(columns)
    masks = list(itertools.product([0, 1], repeat=n))
    frame = pd.DataFrame([{c: (row[c] if m[i] else baseline[c]) for i, c in enumerate(columns)} for m in masks])[columns]
    values = dict(zip(masks, model.predict_proba(frame)[:, 1]))
    phi = {}
    for i, c in enumerate(columns):
        total = 0.0
        for m in masks:
            if m[i]:
                continue
            s = sum(m)
            weight = factorial(s) * factorial(n - s - 1) / factorial(n)
            with_i = list(m)
            with_i[i] = 1
            total += weight * (values[tuple(with_i)] - values[m])
        phi[c] = total
    return phi


def explanation_review(model, X_train, X_test, baseline: dict, include_exam: bool, n_rows: int = 300, seed: int = 42) -> dict:
    """Compare the served local-sensitivity numbers with exact Shapley values and quantify non-additivity."""
    cols = feature_columns(include_exam)
    rng = np.random.default_rng(seed)
    pick = rng.choice(len(X_test), size=min(n_rows, len(X_test)), replace=False)
    gaps_all, gaps_shown, shap_err, abs_diff, top1, overlap4, sign_ok, sign_n, rho = [], [], [], [], [], [], 0, 0, []
    for i in pick:
        row = X_test.iloc[i][cols].to_dict()
        detail = explain_prediction_detail(model, row, baseline, include_exam, top_k=4)
        total = detail["total_change_points"]
        gaps_all.append(abs(detail["sum_all_points"] - total))
        gaps_shown.append(abs(detail["sum_shown_points"] - total))
        phi = exact_shapley(model, row, baseline, cols)
        shap_err.append(abs(sum(phi.values()) * 100 - total))
        local = {f["feature"]: f["impact_raw"] for f in detail["all_factors"]}
        diffs = [abs(local[c] - phi[c] * 100) for c in cols]
        abs_diff.extend(diffs)
        order_local = sorted(cols, key=lambda c: -abs(local[c]))
        order_shap = sorted(cols, key=lambda c: -abs(phi[c]))
        top1.append(order_local[0] == order_shap[0])
        overlap4.append(len(set(order_local[:4]) & set(order_shap[:4])) / 4)
        for c in cols:
            if abs(phi[c] * 100) >= 1:
                sign_n += 1
                sign_ok += int(np.sign(local[c]) == np.sign(phi[c]))
        r = stats.spearmanr([abs(local[c]) for c in cols], [abs(phi[c]) for c in cols]).statistic
        if np.isfinite(r):
            rho.append(float(r))
    num = X_train[[c for c in cols if c in NUMERIC_FULL]]
    corr = num.corr().abs().where(~np.eye(len(num.columns), dtype=bool))
    pairs = sorted(((float(corr.loc[a, b]), a, b) for a, b in itertools.combinations(num.columns, 2)), reverse=True)[:3]
    p_ref = float(model.predict_proba(pd.DataFrame([{c: baseline[c] for c in cols}])[cols])[0, 1])
    q = lambda v: {"mean": float(np.mean(v)), "median": float(np.median(v)), "p95": float(np.percentile(v, 95)), "max": float(np.max(v))}  # noqa: E731
    return {
        "n_students": int(len(pick)), "reference_probability": p_ref, "reference_student": {c: baseline[c] for c in cols},
        "sum_of_all_impacts_minus_total_change_points": q(gaps_all),
        "sum_of_four_shown_minus_total_change_points": q(gaps_shown),
        "exact_shapley_sum_error_points": q(shap_err),
        "served_vs_exact_shapley_abs_difference_points": q(abs_diff),
        "top_feature_agrees_share": float(np.mean(top1)), "top4_overlap_mean": float(np.mean(overlap4)),
        "sign_agreement_share": float(sign_ok / sign_n) if sign_n else None,
        "rank_correlation_mean": float(np.mean(rho)) if rho else None,
        "most_correlated_numeric_pairs": [{"a": a, "b": b, "abs_correlation": r} for r, a, b in pairs],
    }


def feature_labels() -> dict:
    return dict(LABELS)
