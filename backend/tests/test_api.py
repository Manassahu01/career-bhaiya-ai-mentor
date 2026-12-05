import pytest
from fastapi.testclient import TestClient

from app import main as service

client = TestClient(service.app)

STRONG = {
    "branch": "CSE",
    "study_hours": 6,
    "attendance": 92,
    "sleep_hours": 7.5,
    "internet_usage": 2.5,
    "assignments_completed": 18,
    "previous_score": 85,
    "extracurricular": "Yes",
    "exam_score": 88,
}
WEAK = {
    "branch": "MECHANICAL",
    "study_hours": 1,
    "attendance": 55,
    "sleep_hours": 5,
    "internet_usage": 8,
    "assignments_completed": 3,
    "previous_score": 40,
    "extracurricular": "No",
    "exam_score": 35,
}


def test_health():
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["model_loaded"] is True


def test_model_info_reports_metrics():
    info = client.get("/model-info").json()
    for variant in ("full", "early"):
        metrics = info["variants"][variant]["metrics"]
        assert metrics["roc_auc"] > 0.85
        assert len(info["variants"][variant]["compared"]) == 4


def test_strong_student_beats_weak_student():
    strong = client.post("/predict", json=STRONG).json()
    weak = client.post("/predict", json=WEAK).json()
    assert strong["placement_status"] == "Placed" and weak["placement_status"] == "Not Placed"
    assert strong["placement_probability"] > 0.8 > 0.2 > weak["placement_probability"]


def test_response_contains_explanation():
    body = client.post("/predict", json=STRONG).json()
    assert body["model_variant"] == "full"
    assert 1 <= len(body["top_factors"]) <= 4
    assert {"feature", "label", "display", "impact_points"} <= set(body["top_factors"][0])


def test_missing_exam_score_uses_early_warning_model():
    payload = {k: v for k, v in STRONG.items() if k != "exam_score"}
    body = client.post("/predict", json=payload).json()
    assert body["model_variant"] == "early"
    assert all(f["feature"] != "exam_score" for f in body["top_factors"])


def test_gender_is_accepted_but_ignored():
    a = client.post("/predict", json={**STRONG, "gender": "Female"}).json()
    b = client.post("/predict", json={**STRONG, "gender": "Male"}).json()
    assert a["placement_probability"] == b["placement_probability"]


def test_unknown_branch_is_handled():
    assert client.post("/predict", json={**STRONG, "branch": "Law"}).status_code == 200


@pytest.mark.parametrize(
    "change",
    [
        {"attendance": 130},
        {"sleep_hours": 1},
        {"study_hours": -1},
        {"exam_score": 101},
        {"extracurricular": "Maybe"},
        {"unexpected_field": 1},
    ],
)
def test_invalid_input_is_rejected(change):
    assert client.post("/predict", json={**STRONG, **change}).status_code == 422


def test_missing_required_field_is_rejected():
    payload = {k: v for k, v in STRONG.items() if k != "attendance"}
    assert client.post("/predict", json=payload).status_code == 422


@pytest.mark.parametrize(("variant", "probability"), [("full", 0.4618), ("early", 0.3066)])
def test_released_pipelines_on_midrange_synthetic_input(variant, probability):
    student = dict(branch="CSE", study_hours=3, attendance=76, sleep_hours=7, internet_usage=4,
                   assignments_completed=10, previous_score=65, extracurricular="No")
    if variant == "full":
        student["exam_score"] = 66
    response = client.post("/predict", json=student)
    assert response.status_code == 200
    assert response.json()["model_variant"] == variant
    assert response.json()["placement_probability"] == pytest.approx(probability, abs=0.0001)
