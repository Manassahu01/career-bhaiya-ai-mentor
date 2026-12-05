"""Tests for the offline fairness audit: interval maths, metric definitions, small groups, gender exclusion."""

import json
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

from training import fairness as fa
from app.ml.preprocessing import feature_columns, load_dataset, split_xy
from training.fairness_render import render_branch_review, render_explanation_method, render_fairness_audit

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
REPORT = json.loads((BACKEND_DIR / "artifacts" / "fairness_report.json").read_text())


# ----------------------------------------------------------------- interval maths
@pytest.mark.parametrize("k,n", [(0, 10), (5, 10), (10, 10), (3, 7), (82, 100), (1, 400)])
def test_wilson_interval_matches_scipy(k, n):
    ref = stats.binomtest(k, n).proportion_ci(confidence_level=0.95, method="wilson")
    assert np.allclose(fa.wilson_interval(k, n), [ref.low, ref.high], atol=1e-6)


def test_wilson_interval_is_inside_zero_one_and_none_for_empty():
    assert fa.wilson_interval(0, 0) is None
    lo, hi = fa.wilson_interval(0, 5)
    assert lo == 0.0 and 0 < hi < 1               # unlike a normal-approximation interval, never below 0
    lo, hi = fa.wilson_interval(5, 5)
    assert hi == 1.0 and 0 < lo < 1


def test_newcombe_difference_reproduces_the_published_example():
    d = fa.newcombe_difference(56, 70, 48, 80)    # Newcombe (1998), method 10: 0.2000 (0.0524, 0.3339)
    assert d["difference"] == pytest.approx(0.2)
    assert d["ci95"] == pytest.approx([0.0524, 0.3339], abs=1e-3)
    assert d["excludes_zero"] is True


def test_newcombe_interval_for_equal_rates_contains_zero_and_empty_group_is_none():
    d = fa.newcombe_difference(50, 100, 50, 100)
    assert d["difference"] == 0 and d["ci95"][0] < 0 < d["ci95"][1] and d["excludes_zero"] is False
    assert fa.newcombe_difference(1, 5, 0, 0) is None


# ---------------------------------------------------------- stability flags / small groups
@pytest.mark.parametrize("n,status", [(0, "too_small"), (29, "too_small"), (30, "small"), (99, "small"), (100, "adequate")])
def test_status_thresholds(n, status):
    assert fa.status_for(n) == status


def test_proportion_reports_denominator_interval_and_flag():
    p = fa.proportion(3, 8)
    assert (p["k"], p["n"], p["estimate"], p["status"]) == (3, 8, 3 / 8, "too_small")
    assert p["ci95"][0] < 3 / 8 < p["ci95"][1]
    empty = fa.proportion(0, 0)
    assert empty["estimate"] is None and empty["ci95"] is None and empty["status"] == "too_small"


# ------------------------------------------------------------ metric definitions by hand
Y = np.array([1, 1, 1, 1, 0, 0, 0, 0, 0, 0])
PRED = np.array([1, 1, 1, 0, 1, 1, 0, 0, 0, 0])      # tp=3 fn=1 fp=2 tn=4
PROBA = np.where(PRED == 1, 0.8, 0.2)


def test_group_metrics_match_hand_computation_and_use_the_right_denominators():
    g = fa.group_metrics(Y, PRED, PROBA, "toy")
    assert g["counts"] == {"tp": 3, "fp": 2, "fn": 1, "tn": 4}
    expect = {"true_positive_rate": (3, 4), "false_negative_rate": (1, 4), "false_positive_rate": (2, 6), "specificity": (4, 6),
              "precision": (3, 5), "npv": (4, 5), "accuracy": (7, 10), "selection_rate": (5, 10), "actual_placed_rate": (4, 10)}
    for name, (k, n) in expect.items():
        assert (g[name]["k"], g[name]["n"]) == (k, n), name
        assert g[name]["estimate"] == pytest.approx(k / n)
    assert g["true_positive_rate"]["estimate"] + g["false_negative_rate"]["estimate"] == pytest.approx(1)
    assert g["false_positive_rate"]["estimate"] + g["specificity"]["estimate"] == pytest.approx(1)
    assert g["positives"] == 4 and g["negatives"] == 6 and g["status"] == "too_small"


def test_calibration_in_the_large_has_the_right_sign_and_small_groups_get_no_interval():
    y = np.array([1.0] * 80 + [0.0] * 20)
    low = np.full(100, 0.5)                          # predicts 50% but 80% are placed -> observed minus predicted > 0
    c = fa._calibration(y, low, "g", 42)
    assert c["observed_minus_predicted"]["estimate"] == pytest.approx(0.3)
    lo, hi = c["observed_minus_predicted"]["ci95"]
    assert lo > 0 and hi > lo
    tiny = fa._calibration(y[:20], low[:20], "g", 42)
    assert tiny["observed_minus_predicted"]["ci95"] is None and tiny["status"] == "too_small"


def test_ece_is_only_reported_for_groups_large_enough_to_support_it():
    rng = np.random.default_rng(0)
    p = rng.random(fa.MIN_N_FOR_ECE)
    y = (rng.random(len(p)) < p).astype(float)
    big = fa._calibration(y, p, "big", 1)["ece"]
    assert big["reported"] and big["chance_level_mean"] > 0
    assert fa._calibration(y[:50], p[:50], "small", 1)["ece"]["reported"] is False


# ------------------------------------------------------------------ group audit
def _toy_audit(n_small=20):
    rng = np.random.default_rng(1)
    groups = np.array(["A"] * 300 + ["B"] * 300 + ["C"] * n_small)
    p = rng.random(len(groups))
    y = (rng.random(len(groups)) < p).astype(int)
    return y, p, groups


def test_group_vs_rest_comparisons_partition_the_students_and_small_groups_are_not_counted():
    y, p, groups = _toy_audit()
    block = fa.audit_dimension(y, p, 0.5, groups, "toy")
    assert {g["group"]: g["n"] for g in block["groups"]} == {"A": 300, "B": 300, "C": 20}
    pred = (p >= 0.5).astype(int)
    overall = fa._counts(y, pred)
    for c in block["comparisons"]:
        _, total = fa.RATE_DEFINITIONS[c["metric"]](overall, len(y))
        assert c["n_a"] + c["n_b"] == total                  # a group and "all other students" split each rate's denominator
    flagged = {c["group"] for c in block["comparisons"] if not c["reliable"]}
    assert flagged == {"C"}                                   # the 20-student group is marked unreliable
    m = block["multiplicity"]
    assert m["reliable_comparisons"] == sum(c["reliable"] for c in block["comparisons"])
    assert m["intervals_excluding_zero"] <= m["reliable_comparisons"]
    assert m["expected_by_chance_if_no_real_differences"] == pytest.approx(round(0.05 * m["reliable_comparisons"], 1))


def test_pairwise_gender_style_audit_compares_both_directions_once():
    y, p, groups = _toy_audit()
    block = fa.audit_dimension(y, p, 0.5, np.where(groups == "A", "Female", "Male"), "gender", pairwise=True)
    assert {(c["group"], c["versus"]) for c in block["comparisons"]} == {("Female", "Male")}
    assert len(block["comparisons"]) == len(fa.RATE_DEFINITIONS)


def test_threshold_is_applied_through_the_shared_decision_rule():
    y, p, groups = _toy_audit()
    low = fa.audit_dimension(y, p, 0.1, groups, "toy")["groups"][0]["selection_rate"]["estimate"]
    high = fa.audit_dimension(y, p, 0.9, groups, "toy")["groups"][0]["selection_rate"]["estimate"]
    assert low > high


# ------------------------------------------------------------ gender is never a model input
def test_gender_is_not_a_model_feature_anywhere():
    from app import main as service
    for include_exam in (True, False):
        assert "gender" not in feature_columns(include_exam)
    X, y, audit = split_xy(load_dataset(REPO_ROOT / "data" / "student_performance_dataset.csv"), True)
    assert "gender" not in X.columns and list(audit.columns) == ["gender", "branch"]
    for variant, model in service.app.state.runtime.models.items():
        assert "gender" not in list(model.feature_names_in_)
        assert "gender" not in service.app.state.runtime.metadata["variants"][variant]["features"]
        names = " ".join(model.named_steps["prep"].get_feature_names_out())
        assert "gender" not in names


def test_extra_gender_column_cannot_change_a_prediction():
    from app import main as service
    X, _, audit = split_xy(load_dataset(REPO_ROOT / "data" / "student_performance_dataset.csv"), True)
    sample = X.head(200)
    model = service.app.state.runtime.models["full"]
    base = model.predict_proba(sample)[:, 1]
    flipped = sample.assign(gender=np.where(audit.loc[sample.index, "gender"] == "Male", "Female", "Male"))
    assert np.array_equal(base, model.predict_proba(flipped)[:, 1])


def test_serving_code_does_not_import_the_fairness_audit():
    source = "\n".join(p.read_text() for p in (BACKEND_DIR / "app").rglob("*.py"))
    assert "fairness" not in source.replace("fairness audit", "").lower().replace("(fairness)", "")
    assert "training.fairness" not in source


# ------------------------------------------------- the saved report and generated documents
def test_report_is_labelled_synthetic_and_gender_is_declared_excluded():
    assert REPORT["gender_is_model_input"] is False
    assert "synthetic" in REPORT["disclosure"].lower() and "not evidence" in REPORT["disclosure"].lower()
    for doc in ("FAIRNESS_AUDIT.md", "BRANCH_REVIEW.md", "EXPLANATION_METHOD.md"):
        assert "synthetic" in (REPO_ROOT / "docs" / "reports" / doc).read_text().lower().split("\n\n")[0] + (REPO_ROOT / "docs" / "reports" / doc).read_text().lower()[:600]


def test_report_matches_the_saved_models_and_is_not_stale():
    meta = json.loads((BACKEND_DIR / "artifacts" / "metadata.json").read_text())
    src = REPORT["source_models"]
    assert src["trained_at"] == meta["trained_at"], "models were retrained: run `python fairness_audit.py`"
    for v, details in meta["variants"].items():
        assert src["variants"][v]["selected_model"] == details["selected_model"]
        assert src["variants"][v]["threshold"] == details["threshold"]["value"]
        assert details["fairness"]["gender_is_model_input"] is False


def test_every_reported_rate_is_inside_its_own_interval_and_flagged_by_denominator():
    for V in REPORT["variants"].values():
        for key in ("held_out_test", "training_out_of_fold"):
            for dim in ("gender", "branch"):
                for g in V[key][dim]["groups"]:
                    for name in ("true_positive_rate", "false_positive_rate", "selection_rate", "precision", "accuracy"):
                        b = g[name]
                        if b["estimate"] is None:
                            assert b["n"] == 0
                            continue
                        lo, hi = b["ci95"]
                        assert 0 <= lo <= b["estimate"] <= hi <= 1
                        assert b["status"] == fa.status_for(b["n"])
                    assert g["status"] == fa.status_for(min(g["n"], g["positives"], g["negatives"]))


def test_unknown_branch_group_is_flagged_as_unstable_on_the_test_split():
    for V in REPORT["variants"].values():
        unknown = next(g for g in V["held_out_test"]["branch"]["groups"] if g["group"] == "UNKNOWN")
        assert unknown["status"] == "too_small" and unknown["calibration"]["ece"]["reported"] is False
        assert unknown["calibration"]["observed_minus_predicted"]["ci95"] is None


def test_group_sizes_add_up_to_the_evidence_set():
    for V in REPORT["variants"].values():
        for key in ("held_out_test", "training_out_of_fold"):
            for dim in ("gender", "branch"):
                assert sum(g["n"] for g in V[key][dim]["groups"]) == V[key]["n"]


def test_generated_documents_are_exactly_what_the_renderers_produce_from_the_report():
    for name, render in (("FAIRNESS_AUDIT.md", render_fairness_audit), ("BRANCH_REVIEW.md", render_branch_review),
                         ("EXPLANATION_METHOD.md", render_explanation_method)):
        assert (REPO_ROOT / "docs" / "reports" / name).read_text(encoding="utf-8") == render(REPORT), name


def test_documents_do_not_overclaim_fairness():
    text = (REPO_ROOT / "docs" / "reports" / "FAIRNESS_AUDIT.md").read_text().lower()
    assert "not evidence" in text and "absence of a detected gap is not fairness" in text
    assert "is fair" not in text and "are fair" not in text and "proves" not in text
    assert (REPO_ROOT / "docs" / "reports" / "assets" / "fairness_intervals.png").is_file()


def test_branch_review_records_what_was_and_was_not_changed():
    text = (REPO_ROOT / "docs" / "reports" / "BRANCH_REVIEW.md").read_text()
    assert "Nothing was removed and no fairness constraint was added" in text
    meta = json.loads((BACKEND_DIR / "artifacts" / "metadata.json").read_text())
    assert all("branch" in v["features"] for v in meta["variants"].values())      # branch is still an input


def test_branch_review_smoke_on_a_small_sample():
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from training.evaluation import EvalConfig
    from training.modeling import build_preprocessor, split_train_test
    df = load_dataset(REPO_ROOT / "data" / "student_performance_dataset.csv").sample(1500, random_state=0)
    X, y, audit = split_xy(df, True)
    Xtr, Xte, ytr, yte = split_train_test(X, y, 42)
    model = Pipeline([("prep", build_preprocessor(True)), ("model", LogisticRegression(max_iter=1000))]).fit(Xtr, ytr)
    out = fa.branch_review(model, Xtr, ytr, Xte, audit, audit.loc[Xtr.index], True, 0.5, EvalConfig(ablation_repeats=1))
    json.dumps(__import__("training.evaluation", fromlist=["jsonable"]).jsonable(out))
    assert out["ablation_training_cv"]["folds"] == 5
    assert set(out["oof_comparison"]) == {"with_branch", "without_branch"}
    assert 0 <= out["deployed_model_sensitivity"]["students_whose_decision_flips_under_some_branch"] <= 1
