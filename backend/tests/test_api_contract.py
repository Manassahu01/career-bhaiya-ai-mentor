"""API contract: health/readiness, structured errors, student ids, input notices, schema/metadata consistency."""

import json
import logging

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import main as service
from app.core.exceptions import ArtifactError
from app.ml.preprocessing import feature_columns
from app.schemas.prediction import Prediction
from app.services import prediction_service

client = TestClient(service.app)
STUDENT = {
    "branch": "CSE",
    "study_hours": 5.5,
    "attendance": 85,
    "sleep_hours": 7,
    "internet_usage": 3,
    "assignments_completed": 8,
    "previous_score": 78,
    "extracurricular": "Yes",
    "exam_score": 82,
}
RESPONSE_KEYS = {
    "placement_status",
    "placement_probability",
    "decision_threshold",
    "model_variant",
    "model_name",
    "top_factors",
    "explanation",
    "warnings",
    "data_notice",
}


def test_live_ready_and_health_agree_when_the_models_are_loaded():
    assert client.get("/live").json() == {"status": "alive"}
    ready, health = client.get("/ready"), client.get("/health")
    assert ready.status_code == health.status_code == 200 and ready.json() == health.json()
    body = health.json()
    assert body["status"] == "ok" and body["model_loaded"] is True
    assert body["feature_count"] == 9 and set(body["models"]) == {"full", "early"}


def test_health_bodies_contain_no_student_data():
    text = json.dumps([client.get(p).json() for p in ("/live", "/ready", "/health")])
    for fragment in ("student", "gender", "placement_probability", "STU0"):
        assert fragment not in text


def test_openapi_lists_every_endpoint():
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/live", "/ready", "/health", "/model-info", "/predict", "/api/chat"} <= set(paths)


def test_invalid_input_gives_a_structured_422_that_does_not_echo_values():
    r = client.post("/predict", json={**STUDENT, "study_hours": 98765.4, "student_id": "STU 01"})
    body = r.json()
    assert r.status_code == 422 and body["error"]["code"] == "invalid_input"
    assert {"study_hours", "student_id"} <= set(body["error"]["fields"])
    assert all(set(item) == {"loc", "msg", "type"} for item in body["detail"])
    assert "98765" not in r.text and "STU 01" not in r.text


def test_missing_and_malformed_fields_are_rejected_with_the_same_structure():
    r = client.post("/predict", json={k: v for k, v in STUDENT.items() if k != "branch"})
    assert r.status_code == 422 and "branch" in r.json()["error"]["fields"]
    assert client.post("/predict", json={**STUDENT, "extracurricular": "maybe"}).status_code == 422
    assert client.post("/predict", content=b"not json", headers={"Content-Type": "application/json"}).status_code == 422
    assert client.post("/predict", json={**STUDENT, "unexpected": 1}).status_code == 422


def test_unknown_routes_use_the_error_envelope():
    r = client.get("/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_unexpected_failures_return_a_generic_500_without_details(monkeypatch, caplog):
    monkeypatch.setattr(prediction_service, "evaluate_input_warnings", lambda *a, **k: 1 / 0)
    quiet = TestClient(service.app, raise_server_exceptions=False)
    with caplog.at_level(logging.DEBUG):
        r = quiet.post("/predict", json={**STUDENT, "student_id": "STU99999"})
    assert r.status_code == 500 and r.json()["error"]["code"] == "internal_error"
    assert "ZeroDivision" not in r.text and "STU99999" not in r.text and "STU99999" not in caplog.text


@pytest.mark.parametrize("value", ["STU01978", "stu_01978-A", "q-7Z9", 1978, None])
def test_valid_student_ids_are_accepted_and_do_not_change_the_prediction(value):
    base = client.post("/predict", json=STUDENT).json()
    r = client.post("/predict", json={**STUDENT, "student_id": value})
    assert r.status_code == 200 and r.json()["placement_probability"] == base["placement_probability"]
    if isinstance(value, str):
        assert value not in r.text


@pytest.mark.parametrize("value", ["STU 01978", "STU/01978", "a" * 65, "", True, 1.5, ["STU1"], "STU\n1"])
def test_malformed_student_ids_are_rejected(value):
    assert client.post("/predict", json={**STUDENT, "student_id": value}).status_code == 422


def test_student_id_is_optional_and_never_a_model_input_or_logged(caplog):
    assert client.post("/predict", json=STUDENT).status_code == 200
    assert "student_id" not in feature_columns(True) and "student_id" not in feature_columns(False)
    for model in service.app.state.runtime.models.values():
        assert "student_id" not in list(model.feature_names_in_)
    with caplog.at_level(logging.DEBUG):
        assert client.post("/predict", json={**STUDENT, "student_id": "STU99999"}).status_code == 200
    assert "STU99999" not in caplog.text and "5.5" not in caplog.text


def test_schema_documents_the_id_format():
    prop = client.get("/openapi.json").json()["components"]["schemas"]["StudentData"]["properties"]["student_id"]
    assert "STU01978" in prop["description"]


def notices(**changes):
    r = client.post("/predict", json={**STUDENT, **changes})
    assert r.status_code == 200
    return r.json()


def test_a_typical_student_has_no_notices_and_the_response_shape_is_stable():
    body = notices()
    assert body["warnings"] == [] and set(body) == RESPONSE_KEYS
    assert "synthetic" in body["data_notice"].lower()


def test_unknown_branch_is_a_notice_and_is_treated_as_unknown():
    a, b = notices(branch="Law"), notices(branch="zzz")
    assert [w["code"] for w in a["warnings"]] == ["unknown_branch"] and a["warnings"][0]["severity"] == "notice"
    assert a["placement_probability"] == b["placement_probability"]
    assert "Law" not in json.dumps(a)
    assert notices(branch="  cse ")["warnings"] == []


def test_out_of_range_is_an_error_but_unusual_combinations_are_notices():
    assert client.post("/predict", json={**STUDENT, "study_hours": 13}).status_code == 422
    codes = [w["code"] for w in notices(study_hours=12, sleep_hours=12, internet_usage=12)["warnings"]]
    assert "daily_hours_over_24" in codes


def test_contradictory_but_in_range_inputs_get_a_heuristic_notice_not_a_reliability_claim():
    body = notices(exam_score=100, previous_score=0, assignments_completed=0, attendance=20, study_hours=0)
    flagged = [w for w in body["warnings"] if w["code"] == "unusual_combination"]
    assert flagged and flagged[0]["severity"] == "notice"
    text = flagged[0]["message"].lower()
    assert "not a validated detector" in text and "not a measure of reliability" in text and "synthetic" in text
    model = service.app.state.runtime.models["full"]
    expected = model.predict_proba(
        pd.DataFrame(
            [{
                "study_hours": 0,
                "attendance": 20,
                "sleep_hours": 7,
                "internet_usage": 3,
                "assignments_completed": 0,
                "previous_score": 0,
                "exam_score": 100,
                "extracurricular": 1,
                "branch": "CSE",
            }]
        )[feature_columns(True)]
    )[0, 1]
    assert body["placement_probability"] == pytest.approx(expected, abs=1e-4)


def test_no_confidence_or_reliability_field_is_invented():
    body = notices(exam_score=100, previous_score=0, assignments_completed=0, attendance=20)
    assert not any(any(w in key.lower() for w in ("confidence", "reliab", "ood", "trust")) for key in body)
    for notice in body["warnings"]:
        assert set(notice) == {"code", "severity", "message"} and notice["severity"] == "notice"


def test_the_combination_heuristic_is_calibrated_to_be_rare_on_training_data():
    for details in service.app.state.runtime.metadata["variants"].values():
        ref = details["input_reference"]
        assert ref["training_flag_rate"] < 0.01 and "not a validated" in ref["note"]


def test_prediction_matches_its_declared_schema_and_the_metadata():
    runtime = service.app.state.runtime
    for payload in (STUDENT, {k: v for k, v in STUDENT.items() if k != "exam_score"}):
        body = client.post("/predict", json=payload).json()
        Prediction.model_validate(body)
        d = runtime.metadata["variants"][body["model_variant"]]
        assert body["model_name"] == d["selected_model"] and body["decision_threshold"] == d["threshold"]["value"]
        assert [r["feature"] for r in body["explanation"]["reference_student"]] == d["features"]
        assert list(runtime.models[body["model_variant"]].feature_names_in_) == d["features"]


def test_model_info_is_consistent_with_metadata_and_the_environment():
    info = client.get("/model-info").json()
    meta = service.app.state.runtime.metadata
    assert info["trained_at"] == meta["trained_at"] and "synthetic" in info["data_disclosure"].lower()
    assert info["artifact"]["schema_version"] == meta["artifact_schema_version"] and info["artifact"]["runtime"] == meta["runtime"]
    for v, d in info["variants"].items():
        assert d["selected_model"] == meta["variants"][v]["selected_model"]
        assert d["decision_threshold"] == meta["variants"][v]["threshold"]["value"]
        assert d["metrics"] == meta["variants"][v]["metrics"] and len(d["compared"]) == 4


def test_environment_threshold_override_is_applied_and_validated():
    app2 = service.create_app(environ={"PLACEMENT_THRESHOLD": "0.999"})
    r = TestClient(app2).post("/predict", json=STUDENT).json()
    assert r["decision_threshold"] == 0.999 and r["placement_status"] == "Not Placed"
    bad = TestClient(service.create_app(environ={"PLACEMENT_THRESHOLD": "abc"}))
    assert bad.get("/ready").status_code == 503 and bad.get("/ready").json()["error"]["code"] == "invalid_configuration"
    assert isinstance(ArtifactError("x", "y").as_dict(), dict)


def test_predictions_and_explanations_match_the_values_reported_in_phase_3():
    body = notices()
    assert body["placement_probability"] == pytest.approx(0.9716, abs=1e-4)
    assert [(f["feature"], f["impact_points"]) for f in body["top_factors"][:2]] == [
        ("exam_score", 30.3),
        ("extracurricular", 24.6),
    ]
    assert body["explanation"]["reference_probability"] == pytest.approx(0.4248, abs=1e-4)
    assert body["model_name"] == "Logistic Regression" and body["decision_threshold"] == 0.5
    assert "not causes" in body["explanation"]["note"]
