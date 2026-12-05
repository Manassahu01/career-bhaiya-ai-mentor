"""Tests for the Phase 2 evaluation protocol (placement/evaluation.py and the generated reports)."""

import inspect
import json
import re
from pathlib import Path

import numpy as np
import pytest
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier

from training import evaluation as ev
from app.ml.preprocessing import load_dataset, split_xy
from training.docs_render import render_model_evaluation, render_threshold_analysis
from training.modeling import build_preprocessor, candidate_models, split_train_test

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
DATA = REPO_ROOT / "data" / "student_performance_dataset.csv"
STRONG = {
    "branch": "CSE", "study_hours": 6, "attendance": 92, "sleep_hours": 7.5, "internet_usage": 2.5,
    "assignments_completed": 18, "previous_score": 85, "extracurricular": "Yes", "exam_score": 88,
}


# ------------------------------------------------------------------- metrics
Y = np.array([1, 1, 0, 0, 1, 0])
P = np.array([0.9, 0.8, 0.3, 0.6, 0.4, 0.1])


def test_classification_metrics_match_hand_computation_and_sklearn():
    m = ev.classification_metrics(Y, P, 0.5)          # predictions: 1 1 0 1 0 0
    assert m["confusion"] == {"tn": 2, "fp": 1, "fn": 1, "tp": 2}
    for key in ("accuracy", "precision", "recall", "specificity", "f1", "balanced_accuracy"):
        assert m[key] == pytest.approx(2 / 3), key
    assert m["roc_auc"] == pytest.approx(roc_auc_score(Y, P)) == pytest.approx(8 / 9)
    assert m["average_precision"] == pytest.approx(average_precision_score(Y, P))
    assert m["brier"] == pytest.approx(brier_score_loss(Y, P))
    assert m["log_loss"] == pytest.approx(log_loss(Y, P))
    assert m["share_predicted_placed"] == pytest.approx(0.5)


def test_expected_calibration_error_hand_cases():
    assert ev.expected_calibration_error([0, 0, 1, 1], [0.1, 0.1, 0.9, 0.9], n_bins=2) == pytest.approx(0.1)
    assert ev.expected_calibration_error([0, 1, 0, 1], [0.5] * 4, n_bins=2) == pytest.approx(0.0)
    bins = ev.reliability_bins(np.arange(23) % 2, np.linspace(0, 1, 23), n_bins=10)
    sizes = [b["n"] for b in bins]
    assert sum(sizes) == 23 and max(sizes) - min(sizes) <= 1          # equal-frequency bins


def test_ece_reference_under_perfect_calibration_is_positive_and_small():
    ref = ev.ece_under_perfect_calibration(np.linspace(0.05, 0.95, 400), 10, 50, seed=0)
    assert 0 < ref["mean"] < 0.1 and ref["p95"] >= ref["mean"]


def test_prevalence_baseline_brier():
    ref = ev.prevalence_reference([1, 0, 0, 0], [1, 0, 0, 0])
    assert ref["prevalence"] == 0.25 and ref["brier"] == pytest.approx(0.1875)


def test_calibration_slope_of_perfectly_calibrated_logits_is_near_one():
    rng = np.random.default_rng(0)
    p = rng.uniform(0.05, 0.95, 20000)
    y = (rng.random(20000) < p).astype(int)
    fit = ev.calibration_slope_intercept(y, p)
    assert fit["slope"] == pytest.approx(1.0, abs=0.06) and fit["intercept"] == pytest.approx(0.0, abs=0.06)


# ------------------------------------------------------------ bootstrap / pairs
def test_paired_bootstrap_of_identical_models_is_exactly_zero():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 2, 300)
    p = np.clip(y * 0.6 + rng.random(300) * 0.4, 0, 1)
    boot = ev.bootstrap_samples(y, {"a": (p, 0.5), "b": (p.copy(), 0.5)}, n_boot=60, seed=3)
    diff = ev.paired_bootstrap_difference(boot["a"]["log_loss"], boot["b"]["log_loss"])
    assert diff["mean"] == 0 and diff["ci95"] == [0.0, 0.0] and diff["ci_excludes_zero"] is False


def test_bootstrap_interval_contains_the_point_estimate_for_a_stable_metric():
    rng = np.random.default_rng(2)
    y = rng.integers(0, 2, 500)
    p = np.clip(0.2 + 0.6 * y + rng.normal(0, 0.25, 500), 0.01, 0.99)
    boot = ev.bootstrap_samples(y, {"m": (p, 0.5)}, n_boot=200, seed=4)
    lo, hi = ev.interval(boot["m"]["roc_auc"])
    assert lo < ev.classification_metrics(y, p, 0.5)["roc_auc"] < hi


# ------------------------------------------------------------------ thresholds
def test_decision_rule_and_labels_are_inclusive_at_the_threshold():
    assert ev.decide([0.49, 0.5, 0.51], 0.5).tolist() == [0, 1, 1]
    assert ev.decision_label(0.5, 0.5) == "Placed" and ev.decision_label(0.499, 0.5) == "Not Placed"


def test_resolve_threshold_precedence_and_validation():
    meta = {"threshold": {"value": 0.42}}
    assert ev.resolve_threshold("full", meta, {}) == 0.42
    assert ev.resolve_threshold("full", {}, {}) == ev.DEFAULT_THRESHOLD
    assert ev.resolve_threshold("full", meta, {"PLACEMENT_THRESHOLD": "0.6"}) == 0.6
    both = {"PLACEMENT_THRESHOLD": "0.6", "PLACEMENT_THRESHOLD_EARLY": "0.35"}
    assert ev.resolve_threshold("early", meta, both) == 0.35 and ev.resolve_threshold("full", meta, both) == 0.6
    assert ev.resolve_threshold("full", meta, {"PLACEMENT_THRESHOLD": ""}) == 0.42
    for bad in ("abc", "0", "1", "1.5", "-0.1", "nan"):
        with pytest.raises(ValueError, match="strictly between 0 and 1"):
            ev.resolve_threshold("full", meta, {"PLACEMENT_THRESHOLD": bad})


def test_threshold_table_is_monotone_and_consistent():
    rng = np.random.default_rng(5)
    y = rng.integers(0, 2, 600)
    p = np.clip(0.25 + 0.5 * y + rng.normal(0, 0.2, 600), 0.01, 0.99)
    rows = ev.threshold_table(y, p)
    assert [r["recall"] for r in rows] == sorted((r["recall"] for r in rows), reverse=True)
    assert [r["flagged_placed"] for r in rows] == sorted((r["flagged_placed"] for r in rows), reverse=True)
    for r in rows:
        assert r["false_positive_rate"] == pytest.approx(1 - r["specificity"])
        assert r["false_negative_rate"] == pytest.approx(1 - r["recall"])
        assert r["flagged_placed"] + r["flagged_not_placed"] == pytest.approx(1)
        assert r["tp"] + r["fp"] + r["fn"] + r["tn"] == 600


def _folded(neg, pos):
    y = np.r_[np.zeros(len(neg)), np.ones(len(pos))].astype(int)
    p = np.r_[neg, pos]
    return y, p, np.arange(len(y)) % 5


def test_choose_threshold_keeps_default_when_nothing_beats_it():
    y, p, fold = _folded(np.linspace(0.05, 0.40, 200), np.linspace(0.60, 0.95, 200))   # wide clean margin
    out = ev.choose_threshold(p, y, fold, ev.EvalConfig())
    assert out["value"] == 0.5 and out["kept_default"] and out["cost_neutral"]


def test_choose_threshold_moves_only_when_clearly_better():
    y, p, fold = _folded(np.linspace(0.30, 0.58, 200), np.linspace(0.62, 0.95, 200))   # 0.5 mislabels many negatives
    out = ev.choose_threshold(p, y, fold, ev.EvalConfig())
    assert not out["kept_default"] and 0.58 < out["value"] < 0.62
    assert out["improvement_over_default"] > out["standard_error"] > 0


# ------------------------------------------------- equal budget, fair comparison
def test_every_family_gets_the_same_number_of_configurations():
    budget = ev.STANDARD.n_configs
    for name, (_, space) in candidate_models().items():
        configs = ev.sample_configs(space, budget, seed=42)
        size = int(np.prod([len(v) for v in space.values()]))
        assert len(configs) == min(budget, size), name
        assert len({json.dumps(c, sort_keys=True, default=str) for c in configs}) == len(configs)   # distinct
        assert configs == ev.sample_configs(space, budget, seed=42)                                  # seeded
    assert len(ev.sample_configs(candidate_models()["Logistic Regression"][1], budget, 42)) == 8      # whole small space


# ------------------------------------------------- the test set is never used
def test_phase_a_functions_do_not_accept_test_data():
    for fn in (ev.select_model, ev.decide_calibration, ev.oof_probabilities, ev.choose_threshold, ev.feature_group_check):
        assert not [n for n in inspect.signature(fn).parameters if "test" in n.lower()], fn.__name__


@pytest.fixture(scope="module")
def small_split():
    df = load_dataset(DATA).sample(1500, random_state=11).reset_index(drop=True)
    X, y, _ = split_xy(df, True)
    return split_train_test(X, y, 42)


def test_selection_calibration_threshold_and_feature_check_ignore_test_labels(small_split):
    X_train, X_test, y_train, y_test = small_split
    cfg = ev.tiny()
    honest = ev.run_variant(X_train, y_train, X_test, y_test, True, cfg)["report"]
    scrambled = y_test.copy()
    scrambled[:] = np.random.default_rng(0).integers(0, 2, len(scrambled))
    poisoned = ev.run_variant(X_train, y_train, X_test, scrambled, True, cfg)["report"]
    dump = lambda r: json.dumps(ev.phase_a_view(r), sort_keys=True, default=float)   # noqa: E731
    assert dump(honest) == dump(poisoned)                      # every training-only decision is identical ...
    a, b = honest["test"]["deployed"]["accuracy"]["estimate"], poisoned["test"]["deployed"]["accuracy"]["estimate"]
    assert a != b                                              # ... while test metrics do respond to the labels


def test_run_variant_report_structure_and_equal_budget(small_split):
    X_train, X_test, y_train, y_test = small_split
    res = ev.run_variant(X_train, y_train, X_test, y_test, True, ev.tiny())
    rep = res["report"]
    assert [r["configs_evaluated"] for r in rep["selection"]["rows"]] == [2, 2]
    assert rep["selection"]["selected"] == min(rep["selection"]["rows"], key=lambda r: r["cv_log_loss"])["model"]
    assert rep["protocol"]["test_set"].startswith("scored once")
    assert len(rep["feature_group_check"]["rows"]) in (5, 10)
    assert {"estimate", "ci95"} <= set(rep["test"]["deployed"]["roc_auc"])
    assert rep["test"]["deployed"]["ece"]["ci95"] is None      # deliberately no biased bootstrap interval for ECE


def test_calibration_rule_adopts_a_calibrator_for_an_overconfident_model_only(small_split):
    X_train, _, y_train, _ = small_split
    overfit = Pipeline([("prep", build_preprocessor(True)), ("model", DecisionTreeClassifier(random_state=0))])
    assert ev.decide_calibration(X_train, y_train, overfit, ev.tiny())["decision"] in ("sigmoid", "isotonic")
    lr = candidate_models()["Logistic Regression"][0]
    base = Pipeline([("prep", build_preprocessor(True)), ("model", lr)])
    assert ev.decide_calibration(X_train, y_train, base, ev.tiny())["decision"] == "none"


# ------------------------------------------------- no duplicated threshold logic
def test_no_hard_coded_decision_threshold_outside_the_evaluation_module():
    pattern = re.compile(r">=\s*0\.5\b|>\s*0\.5\b")
    for path in ("backend/app/main.py", "backend/app/services/prediction_service.py", "backend/training/train_model.py", "backend/training/modeling.py", "backend/training/reporting.py", "backend/training/docs_render.py"):
        code = (REPO_ROOT / path).read_text(encoding="utf-8")
        assert not pattern.search(code), f"hard-coded 0.5 threshold in {path}"


def test_quick_profile_is_smaller_and_the_api_no_longer_trains_at_start_up():
    # Phase 2 retrained with the quick profile on start-up. Phase 4 removed that: serving only reads artifacts
    # (tests/test_startup_artifacts.py covers the behaviour); the quick profile remains for experiments.
    from app import main as service
    assert ev.EvalConfig.quick().n_configs < ev.STANDARD.n_configs
    assert not re.search(r"import train_model|from train_model|training\.train_model", inspect.getsource(service))


# ---------------------------------------- saved artifacts match the saved report
@pytest.fixture(scope="module")
def saved():
    meta = json.loads((BACKEND_DIR / "artifacts" / "metadata.json").read_text())
    report = json.loads((BACKEND_DIR / "artifacts" / "evaluation_report.json").read_text())
    return meta, report


def test_metadata_is_labelled_synthetic_and_not_real_world_validated(saved):
    meta, report = saved
    assert meta["data"]["source_verified"] is False and "synthetic" in meta["data"]["disclosure"].lower()
    assert meta["evaluation"]["real_world_validated"] is False and "synthetic" in report["disclosure"].lower()
    assert set(meta["variants"]) == set(report["variants"]) == {"full", "early"}
    assert "exam_score" in meta["variants"]["full"]["features"] and "exam_score" not in meta["variants"]["early"]["features"]


def test_metadata_numbers_come_from_the_evaluation_report(saved):
    meta, report = saved
    for variant, details in meta["variants"].items():
        deployed = report["variants"][variant]["test"]["deployed"]
        for key in ("accuracy", "balanced_accuracy", "precision", "recall", "specificity", "f1", "roc_auc",
                    "average_precision", "brier", "log_loss"):
            assert details["metrics"][key] == pytest.approx(deployed[key]["estimate"]), (variant, key)
            lo, hi = details["metrics_ci95"][key]
            assert (lo, hi) == pytest.approx(tuple(deployed[key]["ci95"]))
        assert details["threshold"]["value"] == report["variants"][variant]["threshold"]["value"]
        assert details["selected_model"] == report["variants"][variant]["selection"]["selected"]
        assert details["calibration"]["method"] == report["variants"][variant]["calibration"]["decision"]


def test_generated_documents_match_the_saved_report(saved):
    _, report = saved
    assert report["profile"] == "standard", "docs and README describe the standard profile; run python train_model.py"
    assert (REPO_ROOT / "docs" / "reports" / "MODEL_EVALUATION.md").read_text(encoding="utf-8") == render_model_evaluation(report)
    assert (REPO_ROOT / "docs" / "reports" / "THRESHOLD_ANALYSIS.md").read_text(encoding="utf-8") == render_threshold_analysis(report)


def test_generated_summary_quotes_the_numbers_in_the_saved_report(saved):
    _, report = saved
    readme = (REPO_ROOT / "docs" / "reports" / "GENERATED_MODEL_SUMMARY.md").read_text(encoding="utf-8")
    for variant, rep in report["variants"].items():
        d = rep["test"]["deployed"]
        assert f"{d['accuracy']['estimate'] * 100:.1f}%" in readme, variant
        assert f"{d['roc_auc']['estimate']:.3f}" in readme, variant


def test_comparison_csv_matches_the_report(saved):
    import pandas as pd
    _, report = saved
    for variant, rep in report["variants"].items():
        table = pd.read_csv(BACKEND_DIR / "artifacts" / f"model_comparison_{variant}.csv").set_index("model")
        assert set(table.index) == {r["model"] for r in rep["selection"]["rows"]}
        for r in rep["selection"]["rows"]:
            assert table.loc[r["model"], "cv_log_loss"] == pytest.approx(r["cv_log_loss"])
            assert table.loc[r["model"], "configs_evaluated"] == rep["selection"]["configs_per_family"]


# --------------------------------------------------------- API uses the threshold
def test_api_applies_the_configurable_threshold(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main as service
    client = TestClient(service.app)
    monkeypatch.setitem(service.app.state.runtime.thresholds, "full", 0.999)
    high = client.post("/predict", json=STRONG).json()
    assert high["decision_threshold"] == 0.999 and high["placement_status"] == "Not Placed"
    monkeypatch.setitem(service.app.state.runtime.thresholds, "full", 0.01)
    low = client.post("/predict", json=STRONG).json()
    assert low["placement_status"] == "Placed" and low["placement_probability"] == high["placement_probability"]


def test_model_info_exposes_threshold_calibration_and_disclosure():
    from fastapi.testclient import TestClient
    from app import main as service
    info = TestClient(service.app).get("/model-info").json()
    assert "synthetic" in info["data_disclosure"].lower()
    for variant in ("full", "early"):
        v = info["variants"][variant]
        assert 0 < v["decision_threshold"] < 1 and v["calibration"] in ("none", "sigmoid", "isotonic")
