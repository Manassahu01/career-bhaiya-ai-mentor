"""Model evaluation: selection, uncertainty, calibration, thresholds.

Data-use protocol (enforced by the structure of ``run_variant``):

  PHASE A - training rows only
      select_model          equal-budget tuning + family comparison (repeated stratified CV)
      decide_calibration    keep/skip calibration (cross-validated, training rows)
      oof_probabilities     out-of-fold probabilities of the final model (training rows)
      choose_threshold      decision threshold from those out-of-fold probabilities
      feature_group_check   do four inputs add signal? (training-row CV)
  PHASE B - the only code that touches the held-out test rows
      evaluate_on_test      scores the already-fixed models once; nothing it
                            computes feeds back into any Phase A decision

Nothing in Phase A accepts test data as an argument. ``tests/test_evaluation.py``
checks this by poisoning the test labels and asserting that every Phase A output
is unchanged.

Uncertainty: test-set intervals are percentile bootstrap intervals over test rows
(resampling students). They describe sampling noise in ONE test set for ONE trained
model. They do not include split-to-split variation, retraining variation, model
selection, or any difference between this synthetic file and real students.
Cross-validation folds share training data, so fold-to-fold differences are
tested with the corrected resampled t-test (Nadeau & Bengio) rather than treated
as independent observations.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy import stats
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import (
    GridSearchCV, ParameterGrid, ParameterSampler, RepeatedStratifiedKFold, StratifiedKFold,
)
from sklearn.pipeline import Pipeline

from training.audit import CANDIDATE_REDUNDANT, _fold_scores, paired_difference
from training.modeling import build_preprocessor, candidate_models

# --------------------------------------------------------------------- threshold
from app.ml.thresholds import DEFAULT_THRESHOLD, THRESHOLD_ENV, decide, decision_label, resolve_threshold  # noqa: F401
THRESHOLD_SEARCH_GRID = [round(float(t), 2) for t in np.arange(0.30, 0.7001, 0.01)]
THRESHOLD_REPORT_GRID = [round(float(t), 2) for t in np.arange(0.10, 0.9001, 0.05)]


# ----------------------------------------------------------------------- config
@dataclass(frozen=True)
class EvalConfig:
    profile: str = "standard"
    seed: int = 42
    n_configs: int = 8            # hyper-parameter configurations tried PER family (equal budget)
    n_splits: int = 5
    n_repeats: int = 2
    calib_cv: int = 5
    ece_bins: int = 10
    ece_null_sims: int = 500
    n_boot: int = 2000
    ablation_repeats: int = 3
    families: tuple | None = None  # restrict families (tests only)

    @classmethod
    def quick(cls) -> "EvalConfig":
        """Cheaper settings for the automatic start-up retrain; labelled in the metadata."""
        return cls(profile="quick", n_configs=4, n_repeats=1, ece_null_sims=100, n_boot=300,
                   ablation_repeats=1)


STANDARD = EvalConfig()


# ---------------------------------------------------------------------- metrics
METRICS = ["accuracy", "balanced_accuracy", "precision", "recall", "specificity", "f1",
           "roc_auc", "average_precision", "brier", "log_loss"]
SAMPLED = [*METRICS, "ece"]


def _ratio(a: float, b: float) -> float:
    return float(a / b) if b else float("nan")


def _auc(y: np.ndarray, p: np.ndarray) -> float:
    n1 = int(y.sum())
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    ranks = stats.rankdata(p)
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def _log_loss(y: np.ndarray, p: np.ndarray) -> float:
    p = np.clip(p, 1e-15, 1 - 1e-15)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def confusion_counts(y: np.ndarray, pred: np.ndarray) -> dict:
    return {"tn": int(((y == 0) & (pred == 0)).sum()), "fp": int(((y == 0) & (pred == 1)).sum()),
            "fn": int(((y == 1) & (pred == 0)).sum()), "tp": int(((y == 1) & (pred == 1)).sum())}


def _rates(c: dict) -> dict:
    tp, fp, fn, tn = c["tp"], c["fp"], c["fn"], c["tn"]
    precision, recall = _ratio(tp, tp + fp), _ratio(tp, tp + fn)
    specificity = _ratio(tn, tn + fp)
    f1 = _ratio(2 * precision * recall, precision + recall) if precision == precision and recall == recall else float("nan")
    return {"accuracy": _ratio(tp + tn, tp + tn + fp + fn), "precision": precision, "recall": recall,
            "specificity": specificity, "f1": f1,
            "balanced_accuracy": (recall + specificity) / 2 if recall == recall and specificity == specificity else float("nan")}


def classification_metrics(y, proba, threshold: float) -> dict:
    """Every headline metric for one set of predictions at one threshold."""
    y, proba = np.asarray(y).astype(int), np.asarray(proba, dtype=float)
    pred = decide(proba, threshold)
    counts = confusion_counts(y, pred)
    return {**_rates(counts), "roc_auc": _auc(y, proba),
            "average_precision": float(average_precision_score(y, proba)),
            "brier": float(np.mean((proba - y) ** 2)), "log_loss": _log_loss(y, proba),
            "confusion": counts, "threshold": float(threshold),
            "share_predicted_placed": float(pred.mean())}


# ------------------------------------------------------------------ calibration
def _groups(p: np.ndarray, n_bins: int):
    return np.array_split(np.argsort(p, kind="mergesort"), n_bins)


def reliability_bins(y, p, n_bins: int = 10) -> list[dict]:
    """Equal-frequency bins: sort by predicted probability, cut into n_bins groups of
    (nearly) equal size, compare the mean prediction with the observed placed rate."""
    y, p = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    return [{"n": int(len(g)), "mean_predicted": float(p[g].mean()), "observed_rate": float(y[g].mean())}
            for g in _groups(p, n_bins) if len(g)]


def expected_calibration_error(y, p, n_bins: int = 10) -> float:
    """ECE = sum over bins of (bin size / n) * |observed rate - mean prediction|, equal-frequency bins."""
    y, p = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    return float(sum(len(g) / len(y) * abs(y[g].mean() - p[g].mean()) for g in _groups(p, n_bins) if len(g)))


def ece_under_perfect_calibration(p, n_bins: int, n_sims: int, seed: int) -> dict:
    """Reference for ECE: simulate labels drawn from the model's own probabilities (so the
    model is perfectly calibrated by construction) and record how large ECE still is by chance."""
    p = np.asarray(p, dtype=float)
    rng = np.random.default_rng(seed)
    groups = [g for g in _groups(p, n_bins) if len(g)]
    pm = [p[g].mean() for g in groups]
    sims = []
    for _ in range(n_sims):
        y = (rng.random(len(p)) < p).astype(float)
        sims.append(sum(len(g) / len(p) * abs(y[g].mean() - m) for g, m in zip(groups, pm)))
    return {"mean": float(np.mean(sims)), "p95": float(np.percentile(sims, 95))}


def prevalence_reference(y_train, y_eval) -> dict:
    """Brier score / log loss of the constant 'always predict the training prevalence' model."""
    prevalence = float(np.mean(y_train))
    y = np.asarray(y_eval, dtype=float)
    const = np.full(len(y), prevalence)
    return {"prevalence": prevalence, "brier": float(np.mean((const - y) ** 2)), "log_loss": _log_loss(y, const)}


def calibration_slope_intercept(y, p) -> dict:
    """Logistic recalibration of outcomes on logit(p): slope 1 and intercept 0 mean calibrated."""
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    logit = np.log(p / (1 - p)).reshape(-1, 1)
    fit = LogisticRegression(C=1e6, max_iter=1000).fit(logit, np.asarray(y).astype(int))
    return {"slope": float(fit.coef_[0, 0]), "intercept": float(fit.intercept_[0])}


# --------------------------------------------------------------------- bootstrap
def bootstrap_samples(y, models: dict, n_boot: int, seed: int, ece_bins: int = 10) -> dict:
    """Resample test STUDENTS with replacement; the same resamples are applied to every model,
    which makes differences between models paired.

    ``models`` maps a name to ``(probabilities, threshold)``. Returns name -> metric -> array.
    """
    y = np.asarray(y).astype(int)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(y), size=(n_boot, len(y)))
    out = {name: {m: np.full(n_boot, np.nan) for m in SAMPLED} for name in models}
    for b in range(n_boot):
        yb = y[idx[b]]
        for name, (p, t) in models.items():
            pb = np.asarray(p)[idx[b]]
            counts = confusion_counts(yb, decide(pb, t))
            row = _rates(counts)
            row.update(roc_auc=_auc(yb, pb), average_precision=float(average_precision_score(yb, pb)),
                       brier=float(np.mean((pb - yb) ** 2)), log_loss=_log_loss(yb, pb),
                       ece=expected_calibration_error(yb, pb, ece_bins))
            for m, v in row.items():
                out[name][m][b] = v
    return out


def interval(samples: np.ndarray, level: float = 0.95) -> list[float]:
    lo, hi = np.nanpercentile(samples, [(1 - level) / 2 * 100, (1 + level) / 2 * 100])
    return [float(lo), float(hi)]


def paired_bootstrap_difference(a: np.ndarray, b: np.ndarray) -> dict:
    """Difference of two models' metric over the SAME resamples (a - b)."""
    d = np.asarray(a) - np.asarray(b)
    ci = interval(d)
    return {"mean": float(np.nanmean(d)), "ci95": ci, "ci_excludes_zero": bool(ci[0] > 0 or ci[1] < 0)}


# ---------------------------------------------------------- phase A: selection
def _space_size(space: dict) -> int:
    return int(np.prod([len(v) for v in space.values()]))


def sample_configs(space: dict, n: int, seed: int) -> list[dict]:
    """``n`` distinct configurations (the whole space when it has <= n points)."""
    if _space_size(space) <= n:
        return list(ParameterGrid(space))
    return list(ParameterSampler(space, n_iter=n, random_state=seed))


SCORING = {"log_loss": "neg_log_loss", "roc_auc": "roc_auc", "brier": "neg_brier_score",
           "accuracy": "accuracy", "balanced_accuracy": "balanced_accuracy",
           "average_precision": "average_precision"}
_NEGATED = {"log_loss", "brier"}


def _fold_array(results: dict, metric: str, best: int, k: int) -> np.ndarray:
    values = np.array([results[f"split{i}_test_{metric}"][best] for i in range(k)])
    return -values if metric in _NEGATED else values


def select_model(X, y, include_exam: bool, cfg: EvalConfig) -> dict:
    """Tune every family with the SAME budget on the SAME folds; rank by CV log loss.

    Selection metric: mean cross-validated log loss (a proper scoring rule that also
    rewards sensible probabilities, which this app displays). The family with the lowest
    mean is selected mechanically; no family is favoured. Differences to the selected
    family are reported with a corrected paired test so that near-ties are visible.
    """
    cv = RepeatedStratifiedKFold(n_splits=cfg.n_splits, n_repeats=cfg.n_repeats, random_state=cfg.seed)
    k = cfg.n_splits * cfg.n_repeats
    n_train, n_val = int(len(X) * (1 - 1 / cfg.n_splits)), int(len(X) / cfg.n_splits)
    rows, estimators, folds = [], {}, {}
    for name, (estimator, space) in candidate_models(cfg.seed).items():
        if cfg.families and name not in cfg.families:
            continue
        configs = sample_configs(space, cfg.n_configs, cfg.seed)
        pipe = Pipeline([("prep", build_preprocessor(include_exam)), ("model", estimator)])
        grid = [{key: [value] for key, value in c.items()} for c in configs]
        search = GridSearchCV(pipe, grid, scoring=SCORING, refit="log_loss", cv=cv, n_jobs=-1)
        search.fit(X, y)
        res, best = search.cv_results_, int(search.best_index_)
        per_fold = {m: _fold_array(res, m, best, k) for m in SCORING}
        config_means = -res["mean_test_log_loss"]
        rows.append({
            "model": name, "space_size": _space_size(space), "configs_evaluated": len(configs),
            "cv_log_loss": float(per_fold["log_loss"].mean()), "cv_log_loss_fold_sd": float(per_fold["log_loss"].std(ddof=1)),
            "cv_roc_auc": float(per_fold["roc_auc"].mean()), "cv_roc_auc_std": float(per_fold["roc_auc"].std(ddof=1)),
            "cv_brier": float(per_fold["brier"].mean()), "cv_accuracy": float(per_fold["accuracy"].mean()),
            "cv_balanced_accuracy": float(per_fold["balanced_accuracy"].mean()),
            "cv_average_precision": float(per_fold["average_precision"].mean()),
            "tuning_spread_log_loss": float(config_means.max() - config_means.min()),
            "best_params": {key.replace("model__", ""): (None if v is None else (v.item() if hasattr(v, "item") else v))
                            for key, v in search.best_params_.items()},
        })
        estimators[name], folds[name] = search.best_estimator_, per_fold
    selected = min(rows, key=lambda r: r["cv_log_loss"])["model"]
    for r in rows:
        r["selected"] = r["model"] == selected
        if r["model"] != selected:
            r["paired_vs_selected"] = {
                "log_loss": paired_difference(folds[r["model"]]["log_loss"], folds[selected]["log_loss"], n_train, n_val),
                "roc_auc": paired_difference(folds[r["model"]]["roc_auc"], folds[selected]["roc_auc"], n_train, n_val),
            }
    rows.sort(key=lambda r: r["cv_log_loss"])
    return {"rows": rows, "selected": selected, "estimators": estimators, "folds": folds,
            "folds_total": k}


# ------------------------------------------------------ phase A: calibration
CALIBRATION_ALPHA = 0.05


def decide_calibration(X, y, base, cfg: EvalConfig) -> dict:
    """Is post-hoc calibration worth it? Decided on TRAINING rows only.

    Pre-specified rule: adopt a calibrator only if, over repeated stratified CV on the
    training rows, it lowers log loss (corrected paired p < 0.05) AND lowers mean ECE
    compared with the uncalibrated model. Of the methods that pass, the lowest mean log
    loss is used. Calibrators are always fitted inside the training folds.
    """
    y = np.asarray(y).astype(int)
    cv = RepeatedStratifiedKFold(n_splits=cfg.n_splits, n_repeats=cfg.n_repeats, random_state=cfg.seed)
    methods = ["sigmoid", "isotonic"]
    scores = {m: {"log_loss": [], "brier": [], "ece": []} for m in ["none", *methods]}
    for tr, va in cv.split(X, y):
        Xt, yt, Xv, yv = X.iloc[tr], y[tr], X.iloc[va], y[va]
        probas = {"none": clone(base).fit(Xt, yt).predict_proba(Xv)[:, 1]}
        for m in methods:
            probas[m] = CalibratedClassifierCV(clone(base), method=m, cv=cfg.calib_cv).fit(Xt, yt).predict_proba(Xv)[:, 1]
        for m, p in probas.items():
            scores[m]["log_loss"].append(_log_loss(yv, p))
            scores[m]["brier"].append(float(np.mean((p - yv) ** 2)))
            scores[m]["ece"].append(expected_calibration_error(yv, p, cfg.ece_bins))
    arrays = {m: {k: np.array(v) for k, v in d.items()} for m, d in scores.items()}
    n_train, n_val = int(len(X) * (1 - 1 / cfg.n_splits)), int(len(X) / cfg.n_splits)
    summary = {"none": {k: float(v.mean()) for k, v in arrays["none"].items()}}
    passing = []
    for m in methods:
        diff = {k: paired_difference(arrays[m][k], arrays["none"][k], n_train, n_val) for k in ("log_loss", "brier", "ece")}
        better = diff["log_loss"]["mean"] < 0 and diff["log_loss"]["p"] < CALIBRATION_ALPHA \
            and arrays[m]["ece"].mean() < arrays["none"]["ece"].mean()
        summary[m] = {**{k: float(v.mean()) for k, v in arrays[m].items()},
                      "difference_vs_uncalibrated": diff, "passes_rule": bool(better)}
        if better:
            passing.append(m)
    chosen = min(passing, key=lambda m: summary[m]["log_loss"]) if passing else "none"
    candidate = chosen if chosen != "none" else min(methods, key=lambda m: summary[m]["log_loss"])
    return {"decision": chosen, "candidate_method": candidate, "cv": summary,
            "rule": "adopt only if cross-validated log loss improves (corrected paired p < 0.05) and mean ECE falls",
            "folds": cfg.n_splits * cfg.n_repeats, "fitted_on": "training rows only"}


# ---------------------------------------------------------- phase A: threshold
def oof_probabilities(estimator, X, y, cfg: EvalConfig):
    """Out-of-fold probabilities on the training rows (each row scored by a model that never saw it)."""
    y = np.asarray(y).astype(int)
    skf = StratifiedKFold(n_splits=cfg.n_splits, shuffle=True, random_state=cfg.seed + 1)
    oof, fold = np.zeros(len(y)), np.zeros(len(y), dtype=int)
    for k, (tr, va) in enumerate(skf.split(X, y)):
        oof[va] = clone(estimator).fit(X.iloc[tr], y[tr]).predict_proba(X.iloc[va])[:, 1]
        fold[va] = k
    return oof, fold


def _balanced_accuracy(y: np.ndarray, pred: np.ndarray) -> float:
    return float((pred[y == 1].mean() + (1 - pred[y == 0].mean())) / 2)


def threshold_table(y, proba, grid=THRESHOLD_REPORT_GRID) -> list[dict]:
    """Trade-offs across thresholds. 'Positive' = predicted Placed."""
    y, proba = np.asarray(y).astype(int), np.asarray(proba, dtype=float)
    rows = []
    for t in grid:
        c = confusion_counts(y, decide(proba, t))
        r = _rates(c)
        rows.append({
            "threshold": float(t), "precision": r["precision"], "recall": r["recall"],
            "specificity": r["specificity"], "false_positive_rate": 1 - r["specificity"] if r["specificity"] == r["specificity"] else float("nan"),
            "false_negative_rate": 1 - r["recall"], "npv": _ratio(c["tn"], c["tn"] + c["fn"]),
            "balanced_accuracy": r["balanced_accuracy"], "f1": r["f1"],
            "flagged_placed": float((c["tp"] + c["fp"]) / len(y)),
            "flagged_not_placed": float((c["tn"] + c["fn"]) / len(y)), **c,
        })
    return rows


def choose_threshold(oof, y, fold, cfg: EvalConfig) -> dict:
    """Cost-neutral threshold from training out-of-fold predictions.

    Criterion: balanced accuracy (errors on both classes weighted equally), because the
    real costs of a false positive and a false negative are not specified. Rule: keep the
    conventional 0.5 unless another threshold beats it by more than one standard error of
    the paired per-fold difference, so the threshold does not chase noise. This is a
    neutral default, not an optimum for any particular use; see docs/THRESHOLD_ANALYSIS.md.
    """
    y, oof = np.asarray(y).astype(int), np.asarray(oof)
    k = int(fold.max()) + 1
    grid = THRESHOLD_SEARCH_GRID
    ba = np.array([[_balanced_accuracy(y[fold == f], decide(oof[fold == f], t)) for t in grid] for f in range(k)])
    mean = ba.mean(axis=0)
    best_value = mean.max()
    ties = [i for i, v in enumerate(mean) if v >= best_value - 1e-12]
    i_best = min(ties, key=lambda i: abs(grid[i] - DEFAULT_THRESHOLD))
    i_default = grid.index(DEFAULT_THRESHOLD)
    diff = ba[:, i_best] - ba[:, i_default]
    se = float(diff.std(ddof=1) / np.sqrt(k)) if i_best != i_default else 0.0
    keep_default = i_best == i_default or float(diff.mean()) <= se
    value = DEFAULT_THRESHOLD if keep_default else grid[i_best]
    return {
        "value": float(value), "default": DEFAULT_THRESHOLD, "cost_neutral": True,
        "criterion": "balanced accuracy on training out-of-fold predictions",
        "rule": "keep 0.5 unless another threshold exceeds it by more than one standard error (paired, per fold)",
        "kept_default": bool(keep_default), "best_grid_threshold": float(grid[i_best]),
        "oof_balanced_accuracy_at_best": float(mean[i_best]), "oof_balanced_accuracy_at_default": float(mean[i_default]),
        "improvement_over_default": float(diff.mean()), "standard_error": se,
        "search_grid": [grid[0], grid[-1], 0.01], "folds": k, "selected_on": "training out-of-fold predictions only",
        "oof_table": threshold_table(y, oof),
    }


# --------------------------------------------- phase A: do four inputs add signal?
def feature_group_check(X, y, include_exam: bool, base, cfg: EvalConfig) -> dict:
    """Held-out (CV) change in log loss and AUC when study hours, attendance, sleep or internet
    use are removed, using the selected family's tuned settings. Training rows only."""
    cv = RepeatedStratifiedKFold(n_splits=cfg.n_splits, n_repeats=cfg.ablation_repeats, random_state=cfg.seed)
    n_train, n_val = int(len(X) * (1 - 1 / cfg.n_splits)), int(len(X) / cfg.n_splits)
    estimators = {"selected_family": clone(base.named_steps["model"])}
    if not isinstance(base.named_steps["model"], LogisticRegression):
        estimators["logistic_regression_sensitivity"] = LogisticRegression(max_iter=2000)
    plans = [(c,) for c in CANDIDATE_REDUNDANT] + [tuple(CANDIDATE_REDUNDANT)]
    rows = []
    for label, estimator in estimators.items():
        def build(drop, estimator=estimator):
            return Pipeline([("prep", build_preprocessor(include_exam, drop=drop)), ("model", clone(estimator))])
        baseline = _fold_scores(build(()), X, y, cv)
        for drop in plans:
            alt = _fold_scores(build(drop), X, y, cv)
            rows.append({
                "estimator": label, "model": type(estimator).__name__, "dropped": list(drop),
                "logloss_all_inputs": float(baseline["logloss"].mean()), "logloss_after_drop": float(alt["logloss"].mean()),
                "delta_logloss": paired_difference(alt["logloss"], baseline["logloss"], n_train, n_val),
                "delta_auc": paired_difference(alt["auc"], baseline["auc"], n_train, n_val),
            })
    return {"folds": cfg.n_splits * cfg.ablation_repeats, "fitted_on": "training rows only", "rows": rows,
            "note": "positive delta_logloss = removing the input(s) makes held-out log loss worse"}


# ------------------------------------------------------------- phase B: test set
COMPARED = ["log_loss", "brier", "roc_auc", "average_precision", "accuracy", "balanced_accuracy"]


def _summarise(point: dict, samples: dict) -> dict:
    return {m: {"estimate": point[m], "ci95": interval(samples[m])} for m in METRICS}


def evaluate_on_test(X_test, y_test, y_train, selection: dict, final_model, uncalibrated, calibrated_candidate,
                     threshold: float, cfg: EvalConfig) -> dict:
    """Score the already-fixed models once on the held-out test rows. Descriptive only:
    nothing here is used to choose a model, a calibrator or a threshold."""
    y = np.asarray(y_test).astype(int)
    selected = selection["selected"]
    probas = {name: est.predict_proba(X_test)[:, 1] for name, est in selection["estimators"].items()}
    p_final = final_model.predict_proba(X_test)[:, 1]
    p_uncal = uncalibrated.predict_proba(X_test)[:, 1]
    p_cand = calibrated_candidate.predict_proba(X_test)[:, 1]
    models = {name: (p, DEFAULT_THRESHOLD) for name, p in probas.items()}
    models.update({"__deployed__": (p_final, threshold), "__uncalibrated__": (p_uncal, threshold),
                   "__calibrated_candidate__": (p_cand, threshold)})
    boot = bootstrap_samples(y, models, cfg.n_boot, cfg.seed + 7, cfg.ece_bins)

    def block(name):
        p, t = models[name]
        point = classification_metrics(y, p, t)
        point_ece = expected_calibration_error(y, p, cfg.ece_bins)
        return {**_summarise(point, boot[name]), "confusion": point["confusion"], "threshold": float(t),
                "share_predicted_placed": point["share_predicted_placed"],
                # No bootstrap interval for ECE: resampling inflates it (it is biased upward in small
                # samples). Judge it against ece_perfect_calibration instead; differences between two
                # models ARE bootstrapped (paired), where the bias cancels.
                "ece": {"estimate": point_ece, "ci95": None}}

    families = {name: block(name) for name in probas}
    ref = prevalence_reference(y_train, y)
    deployed = block("__deployed__")
    brier_est = deployed["brier"]["estimate"]
    cal_pairs = {m: paired_bootstrap_difference(boot["__calibrated_candidate__"][m], boot["__uncalibrated__"][m])
                 for m in ("log_loss", "brier", "ece")}
    return {
        "n_test": int(len(y)), "positives": int(y.sum()), "bootstrap_resamples": cfg.n_boot,
        "families_at_default_threshold": families,
        "paired_vs_selected": {
            name: {m: paired_bootstrap_difference(boot[name][m], boot[selected][m]) for m in COMPARED}
            for name in probas if name != selected},
        "deployed": {**deployed, "reliability_bins": reliability_bins(y, p_final, cfg.ece_bins),
                     "ece_perfect_calibration": ece_under_perfect_calibration(p_final, cfg.ece_bins, cfg.ece_null_sims, cfg.seed),
                     "prevalence_reference": ref,
                     "brier_skill_score": float(1 - brier_est / ref["brier"]),
                     "log_loss_skill_score": float(1 - deployed["log_loss"]["estimate"] / ref["log_loss"])},
        "calibration_comparison": {
            "uncalibrated": block("__uncalibrated__"), "calibrated_candidate": block("__calibrated_candidate__"),
            "paired_difference_candidate_minus_uncalibrated": cal_pairs,
            "reliability_uncalibrated": reliability_bins(y, p_uncal, cfg.ece_bins),
            "reliability_candidate": reliability_bins(y, p_cand, cfg.ece_bins),
            "note": "descriptive only; the calibration decision was made on training rows before the test set was scored"},
        "threshold_table_test": threshold_table(y, p_final),
        "_probabilities": {"families": probas, "deployed": p_final},
    }


# ---------------------------------------------------------------- orchestrator
def run_variant(X_train, y_train, X_test, y_test, include_exam: bool, cfg: EvalConfig = STANDARD, log=None) -> dict:
    """Run the whole protocol for one model variant and return report + fitted model."""
    log = log or (lambda *a: None)
    # ---- PHASE A: training rows only (no test data is in scope below this line) ----
    selection = select_model(X_train, y_train, include_exam, cfg)
    selected = selection["selected"]
    base = selection["estimators"][selected]
    log(f"  selected family (lowest CV log loss): {selected}")
    calibration = decide_calibration(X_train, y_train, base, cfg)
    method = calibration["decision"]
    log(f"  calibration decision: {method}")
    if method == "none":
        final = base
    else:
        final = CalibratedClassifierCV(clone(base), method=method, cv=cfg.calib_cv).fit(X_train, np.asarray(y_train).astype(int))
    oof, fold = oof_probabilities(final, X_train, y_train, cfg)
    threshold = choose_threshold(oof, y_train, fold, cfg)
    threshold["oof_calibration"] = calibration_slope_intercept(y_train, oof)
    threshold["oof_ece"] = expected_calibration_error(y_train, oof, cfg.ece_bins)
    threshold["oof_reliability_bins"] = reliability_bins(y_train, oof, cfg.ece_bins)
    log(f"  threshold: {threshold['value']} (kept default: {threshold['kept_default']})")
    candidate = CalibratedClassifierCV(clone(base), method=calibration["candidate_method"], cv=cfg.calib_cv) \
        .fit(X_train, np.asarray(y_train).astype(int))
    group_check = feature_group_check(X_train, y_train, include_exam, base, cfg)
    # ---- PHASE B: the single place the test rows are used ----
    test = evaluate_on_test(X_test, y_test, y_train, selection, final, base, candidate, threshold["value"], cfg)
    return {
        "report": {
            "profile": cfg.profile, "config": {k: v for k, v in cfg.__dict__.items() if k != "families"},
            "protocol": PROTOCOL,
            "selection": {"selected": selected, "rule": "lowest mean cross-validated log loss, applied mechanically",
                          "cv": f"stratified {cfg.n_splits}-fold x {cfg.n_repeats} repeats on training rows",
                          "configs_per_family": cfg.n_configs, "rows": selection["rows"]},
            "calibration": calibration, "threshold": threshold, "feature_group_check": group_check, "test": test,
        },
        "final_model": final, "selected_name": selected,
        "family_models": selection["estimators"],
    }


PROTOCOL = {
    "model_selection": "training rows only: repeated stratified CV, equal tuning budget per family",
    "calibration_decision": "training rows only: cross-validated comparison, calibrators fitted inside training folds",
    "threshold_selection": "training rows only: out-of-fold predictions of the final model",
    "feature_group_check": "training rows only: repeated stratified CV",
    "test_set": "scored once after every decision above was fixed; descriptive; never used for selection, calibration or thresholds",
    "data": "synthetic-looking demo dataset of unverified origin; nothing here is real-world performance",
}


def phase_a_view(report: dict) -> dict:
    """The parts of a report that must not depend on the test set (used by the poisoning test)."""
    sel = {k: v for k, v in report["selection"].items()}
    return {"selection": sel, "calibration": report["calibration"], "threshold": report["threshold"],
            "feature_group_check": report["feature_group_check"]}


def tiny(cfg: EvalConfig | None = None) -> EvalConfig:
    """Small, fast settings for unit tests."""
    return replace(cfg or EvalConfig(), profile="test", n_configs=2, n_splits=3, n_repeats=1, n_boot=40,
                   ece_null_sims=20, ablation_repeats=1, calib_cv=3,
                   families=("Logistic Regression", "Decision Tree"))


def jsonable(obj):
    """numpy -> python, NaN/inf -> None, so every saved file is strict JSON."""
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return jsonable(obj.tolist())
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        return None if not np.isfinite(obj) else float(obj)
    return obj
