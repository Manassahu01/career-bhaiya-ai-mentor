"""Start-up, artifact validation and read-only behaviour: the API must never train or write."""

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main as service
from app.ml import artifacts as art

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
MODELS = BACKEND_DIR / "artifacts"
FILES = ("metadata.json", "placement_full.joblib", "placement_early.joblib")
STUDENT = {
    "branch": "CSE", "study_hours": 5.5, "attendance": 85, "sleep_hours": 7, "internet_usage": 3,
    "assignments_completed": 8, "previous_score": 78, "extracurricular": "Yes", "exam_score": 82,
}


@pytest.fixture
def artifacts_copy(tmp_path):
    """A private copy of the three files the service needs, safe to damage."""
    target = tmp_path / "artifacts"
    target.mkdir()
    for name in FILES:
        shutil.copy2(MODELS / name, target / name)
    return target


def edit_metadata(directory, change):
    path = directory / "metadata.json"
    meta = json.loads(path.read_text())
    change(meta)
    path.write_text(json.dumps(meta))


def snapshot(directory):
    return {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in sorted(Path(directory).iterdir())}


def test_valid_artifacts_load_and_the_service_is_ready():
    loaded = art.load_artifacts(MODELS)
    assert set(loaded.models) == {"full", "early"} and loaded.thresholds == {"full": 0.5, "early": 0.5}
    client = TestClient(service.create_app(MODELS))
    assert client.get("/live").json() == {"status": "alive"}
    body = client.get("/ready").json()
    assert client.get("/ready").status_code == 200 and body["model_loaded"] is True and body["status"] == "ok"
    assert body["artifact_schema_version"] == art.ARTIFACT_SCHEMA_VERSION and body["compatibility_warnings"] == []


def test_default_app_state_is_ready():
    runtime = service.app.state.runtime
    assert runtime.ready and set(runtime.models) == {"full", "early"} and bool(runtime.metadata)


def test_metadata_records_schema_runtime_training_and_checksums():
    meta = json.loads((MODELS / "metadata.json").read_text())
    assert meta["artifact_schema_version"] in art.SUPPORTED_SCHEMA_VERSIONS
    # The manifest records the interpreter that trained the model. Release
    # images take security patch updates within the same Python minor.
    current = art.runtime_versions()
    assert meta["runtime"]["python"] == "3.12.3"
    assert current["python"].split(".")[:2] == meta["runtime"]["python"].split(".")[:2]
    assert meta["runtime"] == {**current, "python": "3.12.3"}
    assert meta["training"]["command"].startswith("python ") and "train_model.py" in meta["training"]["command"]
    assert meta["training"]["seed"] == 42
    assert re.fullmatch(r"[0-9a-f]{64}", meta["training"]["dataset_sha256"])
    assert meta["artifact_files"] == art.build_manifest(MODELS)
    assert meta["data"]["source_verified"] is False and "synthetic" in meta["data"]["disclosure"].lower()
    for v in ("full", "early"):
        assert meta["variants"][v]["input_reference"]["method"] == "squared_mahalanobis_distance"


def truncate(directory):
    path = directory / "placement_full.joblib"
    path.write_bytes(path.read_bytes()[:1000])


def garbage_with_matching_hash(directory):
    path = directory / "placement_early.joblib"
    path.write_bytes(b"this is not a pickle")
    edit_metadata(directory, lambda m: m["artifact_files"]["placement_early.joblib"].update(sha256=art.sha256_file(path)))


FAILURES = [
    ("artifacts_missing", lambda d: shutil.rmtree(d)),
    ("artifacts_missing", lambda d: (d / "placement_full.joblib").unlink()),
    ("artifacts_missing", lambda d: (d / "metadata.json").unlink()),
    ("artifact_corrupt", truncate),
    ("artifact_unreadable", garbage_with_matching_hash),
    ("metadata_invalid", lambda d: (d / "metadata.json").write_text("{not json")),
    ("metadata_invalid", lambda d: (d / "metadata.json").write_text("[1, 2]")),
    ("metadata_invalid", lambda d: edit_metadata(d, lambda m: m.pop("evaluation"))),
    ("metadata_invalid", lambda d: edit_metadata(d, lambda m: m["variants"]["early"].pop("baseline"))),
    ("artifact_schema_unsupported", lambda d: edit_metadata(d, lambda m: m.update(artifact_schema_version=99))),
    ("artifact_schema_unsupported", lambda d: edit_metadata(d, lambda m: m.pop("artifact_schema_version"))),
    ("runtime_incompatible", lambda d: edit_metadata(d, lambda m: m["runtime"]["libraries"].update({"scikit-learn": "0.0.1"}))),
    ("runtime_incompatible", lambda d: edit_metadata(d, lambda m: m["runtime"]["libraries"].update({"numpy": "1.0.0"}))),
    ("artifact_feature_mismatch", lambda d: edit_metadata(d, lambda m: m["variants"]["full"]["features"].reverse())),
    ("artifact_feature_mismatch", lambda d: edit_metadata(d, lambda m: m["variants"]["full"]["features"].append("gender"))),
]


@pytest.mark.parametrize("code,damage", FAILURES)
def test_unusable_artifacts_raise_a_specific_actionable_error(artifacts_copy, code, damage):
    damage(artifacts_copy)
    with pytest.raises(art.ArtifactError) as caught:
        art.load_artifacts(artifacts_copy)
    error = caught.value
    assert error.code == code
    assert error.message and error.action and "train_model.py" in error.action
    assert str(artifacts_copy.parent) not in error.message


def test_runtime_version_mismatch_message_names_both_versions(artifacts_copy):
    edit_metadata(artifacts_copy, lambda m: m["runtime"]["libraries"].update({"scikit-learn": "0.0.1"}))
    with pytest.raises(art.ArtifactError, match=r"0\.0\.1.*" + re.escape(art.library_version("scikit-learn"))):
        art.load_artifacts(artifacts_copy)


def test_tolerable_runtime_differences_load_with_warnings(artifacts_copy):
    now = art.library_version("pandas")
    edit_metadata(artifacts_copy, lambda m: m["runtime"]["libraries"].update({"pandas": "0.0.1", "joblib": "0.0.1"}))
    loaded = art.load_artifacts(artifacts_copy)
    assert len(loaded.warnings) == 2 and all(now in w or "joblib" in w for w in loaded.warnings)


def test_invalid_threshold_configuration_is_reported_not_ignored():
    with pytest.raises(art.ArtifactError) as caught:
        art.load_artifacts(MODELS, environ={"PLACEMENT_THRESHOLD": "1.5"})
    assert caught.value.code == "invalid_configuration" and "PLACEMENT_THRESHOLD" in caught.value.message
    ok = art.load_artifacts(MODELS, environ={"PLACEMENT_THRESHOLD_EARLY": "0.4"})
    assert ok.thresholds == {"full": 0.5, "early": 0.4}


def test_command_line_check_exit_codes(artifacts_copy, tmp_path):
    env = {**os.environ, "PYTHONPATH": str(BACKEND_DIR)}

    def run(*args):
        return subprocess.run(
            [sys.executable, "-m", "app.ml.artifacts", *args],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
        )

    assert run(str(artifacts_copy)).returncode == 0
    bad = run(str(tmp_path / "nowhere"))
    assert bad.returncode == 1 and "artifacts_missing" in bad.stderr and "train_model.py" in bad.stderr


def test_api_reports_unavailable_models_honestly(tmp_path):
    client = TestClient(service.create_app(tmp_path / "nowhere"))
    assert client.get("/live").status_code == 200
    for path in ("/ready", "/health"):
        r = client.get(path)
        assert r.status_code == 503
        body = r.json()
        assert body["status"] == "unavailable" and body["model_loaded"] is False and body["error"]["code"] == "artifacts_missing"
        assert "train_model.py" in body["error"]["action"]
    assert client.get("/model-info").status_code == 503
    r = client.post("/predict", json=STUDENT)
    assert r.status_code == 503 and r.json()["error"]["code"] == "artifacts_missing" and "probability" not in r.text
    assert not (tmp_path / "nowhere").exists()


def test_bad_artifacts_never_produce_a_successful_health_response(artifacts_copy):
    truncate(artifacts_copy)
    client = TestClient(service.create_app(artifacts_copy))
    assert client.get("/health").status_code == 503 and client.get("/health").json()["error"]["code"] == "artifact_corrupt"
    assert client.post("/predict", json=STUDENT).status_code == 503


def test_strict_startup_refuses_to_start(tmp_path):
    with pytest.raises(art.ArtifactError):
        service.create_app(tmp_path / "nowhere", environ={"PLACEMENT_STRICT_STARTUP": "1"})
    env = {
        **os.environ,
        "PYTHONPATH": str(BACKEND_DIR),
        "PLACEMENT_STRICT_STARTUP": "1",
        "PLACEMENT_MODELS_DIR": str(tmp_path / "nowhere"),
    }
    done = subprocess.run([sys.executable, "-c", "import app.main"], cwd=REPO_ROOT, env=env, capture_output=True, text=True)
    assert done.returncode != 0 and "artifacts_missing" in done.stderr


def test_importing_the_app_does_not_import_or_run_training():
    code = "import sys, app.main; assert 'training.train_model' not in sys.modules; assert app.main.app.state.runtime.ready; print('ok')"
    env = {**os.environ, "PYTHONPATH": str(BACKEND_DIR)}
    done = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, env=env, capture_output=True, text=True)
    assert done.returncode == 0 and "ok" in done.stdout, done.stderr


def test_serving_modules_contain_no_training_or_file_writing():
    forbidden = re.compile(
        r"import train_model|from train_model|training\.train_model|subprocess|joblib\.dump|\.write_text|\.write_bytes|open\([^)]*['\"][wa]|os\.replace|\.mkdir\(|shutil\."
    )
    for path in sorted((BACKEND_DIR / "app").rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        text = re.sub(r'""".*?"""', "", text, flags=re.S)
        hits = [m.group(0) for m in forbidden.finditer(text)]
        assert not hits, f"{path.relative_to(BACKEND_DIR)} contains {hits}"


def test_serving_does_not_modify_the_artifact_directory(artifacts_copy):
    before = snapshot(artifacts_copy)
    client = TestClient(service.create_app(artifacts_copy))
    for _ in range(5):
        assert client.post("/predict", json=STUDENT).status_code == 200
    client.get("/model-info"), client.get("/ready")
    assert snapshot(artifacts_copy) == before


def _unprivileged_runner():
    if os.name != "posix":
        return None
    if os.geteuid() == 0:
        return ["setpriv", "--reuid=65534", "--regid=65534", "--clear-groups"] if shutil.which("setpriv") else None
    return []


def test_service_starts_and_predicts_from_a_read_only_tree_as_an_unprivileged_user():
    runner = _unprivileged_runner()
    if runner is None:
        pytest.skip("cannot drop privileges on this system")
    tree = Path(tempfile.mkdtemp(dir="/tmp"))
    try:
        shutil.copytree(BACKEND_DIR / "app", tree / "app")
        (tree / "artifacts").mkdir()
        for name in FILES:
            shutil.copy2(MODELS / name, tree / "artifacts" / name)
        for p in [tree, *tree.rglob("*")]:
            p.chmod(0o555 if p.is_dir() else 0o444)
        code = (
            "import app.main as m, json\nfrom fastapi.testclient import TestClient\nc = TestClient(m.app)\n"
            "assert c.get('/ready').status_code == 200\n"
            f"assert c.post('/predict', json={json.dumps(STUDENT)}).status_code == 200\nprint('read-only ok')"
        )
        done = subprocess.run(
            [*runner, sys.executable, "-B", "-c", code],
            cwd=tree,
            capture_output=True,
            text=True,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "HOME": "/nonexistent"},
        )
        assert done.returncode == 0 and "read-only ok" in done.stdout, done.stderr
        probe = subprocess.run([*runner, sys.executable, "-c", "open('artifacts/probe','w')"], cwd=tree, capture_output=True, text=True)
        assert probe.returncode != 0
    finally:
        for p in [tree, *tree.rglob("*")]:
            p.chmod(0o755 if p.is_dir() else 0o644)
        shutil.rmtree(tree, ignore_errors=True)


def test_several_workers_start_without_racing_over_artifacts(artifacts_copy):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    before = snapshot(artifacts_copy)
    env = {
        **os.environ,
        "PYTHONPATH": str(BACKEND_DIR),
        "PLACEMENT_MODELS_DIR": str(artifacts_copy),
        "PLACEMENT_STRICT_STARTUP": "1",
    }
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--app-dir", str(BACKEND_DIR), "--host", "127.0.0.1", "--port", str(port), "--workers", "3"],
        cwd=REPO_ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline, ready = time.time() + 40, False
        while time.time() < deadline and not ready:
            try:
                ready = urllib.request.urlopen(f"http://127.0.0.1:{port}/ready", timeout=2).status == 200
            except OSError:
                time.sleep(0.3)
        assert ready, "service did not become ready"
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/predict",
            data=json.dumps(STUDENT).encode(),
            headers={"Content-Type": "application/json"},
        )
        assert all(urllib.request.urlopen(request, timeout=5).status == 200 for _ in range(12))
    finally:
        proc.terminate()
        proc.wait(timeout=15)
    assert snapshot(artifacts_copy) == before
