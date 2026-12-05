"""Frontend contract and SPA serving verification.

* Recorded API fixtures used by Vitest React tests must match the live FastAPI API shapes.
* FastAPI serves the Vite-built SPA (`frontend/dist/index.html` and `/assets/*`).
* Vitest React 18 UI suite runs cleanly when Node/Vitest dependencies are installed.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main as service

REPO_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = REPO_ROOT / "frontend"
FIXTURES_DIR = FRONTEND_DIR / "tests" / "fixtures"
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


def fixture(name: str) -> dict:
    return json.loads((FIXTURES_DIR / f"{name}.json").read_text(encoding="utf-8"))


def same_shape(recorded, live, path=""):
    """Same keys, same JSON types, recursively."""
    def kinds(v):
        return "number" if isinstance(v, (int, float)) and not isinstance(v, bool) else type(v).__name__

    assert kinds(recorded) == kinds(live) or None in (recorded, live), f"{path}: {kinds(recorded)} vs {kinds(live)}"
    if isinstance(recorded, dict):
        assert set(recorded) == set(live), f"{path}: keys {sorted(set(recorded) ^ set(live))} differ"
        for key in recorded:
            same_shape(recorded[key], live[key], f"{path}/{key}")
    elif isinstance(recorded, list) and recorded and live:
        same_shape(recorded[0], live[0], f"{path}[0]")


def test_recorded_responses_have_the_shape_of_the_live_api():
    up = TestClient(service.app)
    down = TestClient(service.create_app("/nonexistent-models-directory"))
    early = {k: v for k, v in STUDENT.items() if k != "exam_score"}
    noticed = {
        **STUDENT,
        "branch": "Law",
        "study_hours": 12,
        "sleep_hours": 12,
        "internet_usage": 12,
        "exam_score": 100,
        "previous_score": 0,
        "assignments_completed": 0,
        "attendance": 20,
    }
    pairs = {
        "model_info": up.get("/model-info").json(),
        "ready": up.get("/health").json(),
        "predict_full": up.post("/predict", json=STUDENT).json(),
        "predict_early": up.post("/predict", json=early).json(),
        "predict_notices": up.post("/predict", json=noticed).json(),
        "invalid_422": up.post("/predict", json={**STUDENT, "study_hours": 99}).json(),
        "unavailable_503": down.get("/health").json(),
    }
    for name, live in pairs.items():
        same_shape(fixture(name), live, name)
    assert [w["code"] for w in fixture("predict_notices")["warnings"]] == [
        "unknown_branch",
        "daily_hours_over_24",
        "unusual_combination",
    ]


def test_recorded_fixtures_contain_no_student_data_beyond_the_synthetic_example():
    text = " ".join(p.read_text(encoding="utf-8") for p in FIXTURES_DIR.glob("*.json"))
    assert "STU0" not in text and "gender" not in text.lower()


def test_fastapi_serves_built_vite_spa_and_assets():
    dist_dir = FRONTEND_DIR / "dist"
    if not (dist_dir / "index.html").is_file():
        pytest.skip("frontend/dist/index.html is not built yet; run `npm --prefix frontend run build`")

    client = TestClient(service.app)
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert '<div id="root"></div>' in root_res.text

    for asset in sorted((dist_dir / "assets").iterdir()):
        r = client.get(f"/assets/{asset.name}")
        assert r.status_code == 200, asset.name


@pytest.mark.skipif(
    shutil.which("npm") is None or not (FRONTEND_DIR / "node_modules" / "vitest").is_dir(),
    reason="Frontend npm dependencies (vitest) are not installed here",
)
def test_frontend_vitest_suite_passes():
    npm_cmd = shutil.which("npm.cmd") or shutil.which("npm")
    done = subprocess.run([npm_cmd, "test"], cwd=FRONTEND_DIR, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-1000:]
