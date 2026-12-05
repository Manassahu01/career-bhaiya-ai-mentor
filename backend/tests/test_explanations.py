"""Tests for the explanation method: formula, additivity, exact Shapley, API output and cautionary wording."""

import itertools
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import main as service
from app.ml.explanations import explain_prediction, explain_prediction_detail, reference_student_display
from app.ml.preprocessing import feature_columns, load_dataset, split_xy
from training.fairness import exact_shapley
from training.modeling import split_train_test

REPO_ROOT = Path(__file__).resolve().parents[2]
STUDENT = {
    "branch": "CSE", "study_hours": 5.5, "attendance": 85, "sleep_hours": 7, "internet_usage": 3,
    "assignments_completed": 8, "previous_score": 78, "extracurricular": "Yes", "exam_score": 82,
}
REFERENCE = {
    "study_hours": 3.0, "attendance": 70.0, "sleep_hours": 6.0, "internet_usage": 4.0, "assignments_completed": 10.0,
    "previous_score": 60.0, "exam_score": 55.0, "extracurricular": 0, "branch": "CSE",
}


class AdditiveToy:
    W = {
        "study_hours": 0.010, "attendance": 0.002, "sleep_hours": 0.004, "internet_usage": -0.005,
        "assignments_completed": 0.006, "previous_score": 0.001, "exam_score": 0.003,
    }

    def predict_proba(self, frame):
        p = 0.05 + sum(w * frame[c].astype(float) for c, w in self.W.items())
        p = p.to_numpy()
        return np.column_stack([1 - p, p])


class InteractionToy:
    def predict_proba(self, frame):
        p = (
            (frame["study_hours"].astype(float) / 12.0)
            * (frame["exam_score"].astype(float) / 100.0)
            * (frame["attendance"].astype(float) / 100.0)
        )
        p = p.to_numpy()
        return np.column_stack([1 - p, p])


ROW = {**REFERENCE, "study_hours": 9.0, "exam_score": 90.0, "attendance": 95.0, "branch": "IT", "extracurricular": 1}


def test_local_sensitivity_matches_an_independent_hand_computation():
    runtime = service.app.state.runtime
    model, columns = runtime.models["full"], feature_columns(True)
    base = runtime.metadata["variants"]["full"]["baseline"]
    row = {**{c: base[c] for c in columns}, "study_hours": 8.0, "exam_score": 90.0, "branch": "IT", "extracurricular": 1}
    detail = explain_prediction_detail(model, row, base, True, top_k=9)

    def prob(r):
        return float(model.predict_proba(pd.DataFrame([r])[columns])[0, 1])

    p, p0 = prob(row), prob({c: base[c] for c in columns})
    for f in detail["all_factors"]:
        c = f["feature"]
        backward = p - prob({**row, c: base[c]})
        forward = prob({**{k: base[k] for k in columns}, c: row[c]}) - p0
        assert f["impact_raw"] == pytest.approx(0.5 * (backward + forward) * 100, abs=1e-9)
    assert detail["probability"] == pytest.approx(p) and detail["reference_probability"] == pytest.approx(p0)
    assert detail["total_change_points"] == pytest.approx((p - p0) * 100)


def test_factor_list_is_sorted_by_magnitude_truncated_and_keeps_the_public_fields():
    runtime = service.app.state.runtime
    base = runtime.metadata["variants"]["full"]["baseline"]
    row = {**{c: base[c] for c in feature_columns(True)}, "exam_score": 95.0, "extracurricular": 1}
    top = explain_prediction(runtime.models["full"], row, base, True, top_k=3)
    assert len(top) == 3 and set(top[0]) == {"feature", "label", "display", "impact_points"}
    assert [abs(f["impact_points"]) for f in top] == sorted((abs(f["impact_points"]) for f in top), reverse=True)


def test_additive_model_local_sensitivity_equals_exact_shapley_and_sums_exactly():
    toy, cols = AdditiveToy(), feature_columns(True)
    detail = explain_prediction_detail(toy, ROW, REFERENCE, True, top_k=9)
    phi = exact_shapley(toy, ROW, REFERENCE, cols)
    for f in detail["all_factors"]:
        assert f["impact_raw"] == pytest.approx(phi[f["feature"]] * 100, abs=1e-9)
        expected = AdditiveToy.W[f["feature"]] * (ROW[f["feature"]] - REFERENCE[f["feature"]]) if f["feature"] in AdditiveToy.W else 0.0
        assert phi[f["feature"]] == pytest.approx(expected, abs=1e-12)
    assert detail["sum_all_points"] == pytest.approx(detail["total_change_points"], abs=1e-9)


def test_with_interactions_the_served_numbers_do_not_add_up_but_exact_shapley_does():
    toy, cols = InteractionToy(), feature_columns(True)
    detail = explain_prediction_detail(toy, ROW, REFERENCE, True, top_k=9)
    assert abs(detail["sum_all_points"] - detail["total_change_points"]) > 0.5
    phi = exact_shapley(toy, ROW, REFERENCE, cols)
    assert sum(phi.values()) * 100 == pytest.approx(detail["total_change_points"], abs=1e-9)


def test_exact_shapley_efficiency_and_dummy_property_on_the_deployed_model():
    runtime = service.app.state.runtime
    model, cols = runtime.models["full"], feature_columns(True)
    base = runtime.metadata["variants"]["full"]["baseline"]
    row = {**{c: base[c] for c in cols}, "exam_score": 88.0, "assignments_completed": 17.0, "extracurricular": 1}
    phi = exact_shapley(model, row, base, cols)
    p = model.predict_proba(pd.DataFrame([row])[cols])[0, 1]
    p0 = model.predict_proba(pd.DataFrame([{c: base[c] for c in cols}])[cols])[0, 1]
    assert sum(phi.values()) == pytest.approx(p - p0, abs=1e-9)
    for c in cols:
        if row[c] == base[c]:
            assert phi[c] == pytest.approx(0.0, abs=1e-12)
    assert len(list(itertools.product([0, 1], repeat=len(cols)))) == 512


def test_real_model_is_measurably_non_additive_on_test_students():
    runtime = service.app.state.runtime
    X, y, _ = split_xy(load_dataset(REPO_ROOT / "data" / "student_performance_dataset.csv"), True)
    _, Xte, _, _ = split_train_test(X, y, 42)
    base = runtime.metadata["variants"]["full"]["baseline"]
    gaps = []
    for i in range(0, 300, 6):
        d = explain_prediction_detail(runtime.models["full"], Xte.iloc[i].to_dict(), base, True)
        gaps.append(abs(d["sum_all_points"] - d["total_change_points"]))
    assert max(gaps) > 1.0


@pytest.fixture(scope="module")
def client():
    return TestClient(service.app)


def test_prediction_includes_explicit_reference_student_and_additivity_gap(client):
    runtime = service.app.state.runtime
    body = client.post("/predict", json=STUDENT).json()
    ex = body["explanation"]
    assert len(ex["reference_student"]) == 9 and {r["feature"] for r in ex["reference_student"]} == set(feature_columns(True))
    expected_ref = float(
        runtime.models["full"].predict_proba(
            pd.DataFrame([runtime.metadata["variants"]["full"]["baseline"]])[feature_columns(True)]
        )[0, 1]
    )
    assert ex["reference_probability"] == pytest.approx(expected_ref, abs=1e-4)
    assert ex["total_change_points"] == pytest.approx((body["placement_probability"] - ex["reference_probability"]) * 100, abs=0.2)
    assert ex["sum_of_shown_points"] == pytest.approx(sum(f["impact_points"] for f in body["top_factors"]), abs=0.3)
    assert "not causes" in ex["note"] and "do not add up exactly" in ex["note"]
    assert "not causal" in ex["method"] and "not Shapley" in ex["method"]


def test_early_model_reference_student_has_no_exam_score(client):
    body = client.post("/predict", json={k: v for k, v in STUDENT.items() if k != "exam_score"}).json()
    assert body["model_variant"] == "early"
    assert len(body["explanation"]["reference_student"]) == 8
    assert all(f["feature"] != "exam_score" for f in body["top_factors"] + body["explanation"]["reference_student"])


def test_reference_student_display_is_readable():
    shown = {r["feature"]: r["display"] for r in reference_student_display(REFERENCE, True)}
    assert shown["extracurricular"] == "No" and shown["branch"] == "CSE" and shown["attendance"].endswith("%")


BANNED = [
    r"\bwill (raise|increase|improve|boost|lift|lower|reduce) (your|his|her|their|the|a student)",
    r"\bto (raise|boost|improve|increase|maximi[sz]e) (your|his|her|their|the student's) (chance|probability|odds)",
    r"\bif you (study|attend|increase|raise|improve|sleep|complete)",
    r"\bimprove your chances\b",
    r"\bboost your chances\b",
    r"\byou should (study|attend|increase)",
    r"\b(causes?|caused|causing) (a |the )?(higher|lower|increase|decrease|placement)",
    r"\bbecause (of )?your\b",
    r"\bleads? to (a )?(higher|lower) (chance|probability)",
]


def _texts():
    ui_text = "\n".join(
        p.read_text(encoding="utf-8")
        for p in sorted((REPO_ROOT / "frontend" / "src").rglob("*.tsx"))
    )
    out = {
        "ui": ui_text,
        "readme": (REPO_ROOT / "README.md").read_text(encoding="utf-8"),
        "backend": "\n".join(
            p.read_text(encoding="utf-8")
            for p in sorted((REPO_ROOT / "backend" / "app").rglob("*.py"))
        ),
    }
    for doc in sorted((REPO_ROOT / "docs").rglob("*.md")):
        out[doc.relative_to(REPO_ROOT / "docs").as_posix()] = doc.read_text(encoding="utf-8")
    return out


_TEXT_ITEMS = list(_texts().items())


@pytest.mark.parametrize("name,text", _TEXT_ITEMS, ids=[k for k, _ in _TEXT_ITEMS])
def test_no_text_implies_that_changing_an_input_would_change_an_outcome(name, text):
    for pattern in BANNED:
        hit = re.search(pattern, text, re.I)
        assert not hit, f"{name}: causal or advisory phrasing {hit.group(0)!r}"


def test_ui_states_reference_student_and_non_additivity_and_drops_the_old_wording():
    ui = _texts()["ui"]
    assert "What this estimate is most sensitive to" in ui and "Compared with a reference student" in ui
    assert "not causes" in ui and "do not add up exactly" in ui and "Show the reference student" in ui
    assert "which need not match" in ui or "need not match" in ui
    for old in ("What moved this estimate", "Compared with an average student", "pushed it up or down"):
        assert old not in ui
    assert "average student" not in _texts()["readme"].lower()


def test_documents_distinguish_sensitivity_from_causal_and_shapley():
    text = (REPO_ROOT / "docs" / "reports" / "EXPLANATION_METHOD.md").read_text().replace("*", "")
    for must in ("not causal", "Shapley", "reference student", "Contributions add up", "not an average of real students"):
        assert must in text
