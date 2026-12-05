"""Dependency pins, Python support, Docker / Render / CI configuration."""

import importlib.metadata as md
import py_compile
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import yaml
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet

from app.ml import artifacts as art

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
DIRECT = ("requirements.txt", "requirements-train.txt", "requirements-dev.txt")


def requirement_lines(name):
    return [
        line.strip()
        for line in (BACKEND_DIR / name).read_text().splitlines()
        if line.strip() and not line.startswith(("#", "-r"))
    ]


def pins():
    out = {}
    for name in DIRECT:
        for line in requirement_lines(name):
            req = Requirement(line)
            out[req.name.lower()] = str(next(iter(req.specifier)).version)
    return out


def constraints():
    lines = [
        line
        for line in (BACKEND_DIR / "constraints.txt").read_text().splitlines()
        if line.strip() and not line.startswith("#")
    ]
    return {Requirement(line).name.lower(): str(next(iter(Requirement(line).specifier)).version) for line in lines}


def test_every_direct_requirement_is_pinned_exactly():
    for name in DIRECT:
        for line in requirement_lines(name):
            assert re.fullmatch(r"[A-Za-z0-9_.-]+==[0-9][A-Za-z0-9_.+!-]*", line), f"{name}: '{line}' is not an exact pin"


def test_constraints_pin_everything_and_agree_with_the_direct_pins():
    cons = constraints()
    for pkg, version in pins().items():
        assert cons.get(pkg) == version, f"{pkg}: requirements say {version}, constraints say {cons.get(pkg)}"
    assert len(cons) >= len(pins())
    assert all(
        "==" in line
        for line in (BACKEND_DIR / "constraints.txt").read_text().splitlines()
        if line.strip() and not line.startswith("#")
    )


def test_installed_direct_dependencies_equal_the_pins():
    for pkg, version in pins().items():
        installed = md.version(pkg)
        assert installed == version, (
            f"{pkg} {installed} is installed but {version} is pinned: "
            "install with `pip install -r backend/requirements-dev.txt -c backend/constraints.txt`"
        )


def test_tracked_libraries_in_the_artifacts_match_the_pinned_environment():
    recorded = __import__("json").loads((BACKEND_DIR / "artifacts" / "metadata.json").read_text())["runtime"]["libraries"]
    cons = constraints()
    for lib in art.TRACKED_LIBRARIES:
        assert recorded[lib] == cons[lib.lower()], (
            f"artifacts were built with {lib} {recorded[lib]}, constraints pin {cons[lib.lower()]}"
        )


def test_supported_python_matches_what_the_pinned_libraries_actually_require():
    project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())["project"]
    declared = SpecifierSet(project["requires-python"])
    for pkg in ("scikit-learn", "numpy", "pandas", "scipy"):
        needed = SpecifierSet(md.metadata(pkg)["Requires-Python"])
        for minor in range(8, 20):
            version = f"3.{minor}.0"
            if declared.contains(version):
                assert needed.contains(version), f"{pkg} cannot run on supported Python {version}"
    assert str(declared) == str(SpecifierSet(">=3.12,<3.13"))
    assert declared.contains(f"{sys.version_info.major}.{sys.version_info.minor}.0")
    base = re.findall(r"^FROM python:(\d+\.\d+)", (REPO_ROOT / "Dockerfile").read_text(), re.M)[-1]
    assert declared.contains(base + ".0") and base == "3.12"


@pytest.fixture(scope="module")
def dockerfile():
    return (REPO_ROOT / "Dockerfile").read_text()


def instructions(text):
    return [line.strip() for line in text.replace("\\\n", " ").splitlines() if line.strip() and not line.startswith("#")]


def test_docker_image_runs_as_a_non_root_user_with_read_only_code(dockerfile):
    ins = instructions(dockerfile)
    users = [i for i in ins if i.startswith("USER ")]
    assert users and users[-1].split()[1].split(":")[0] not in {"root", "0"}
    assert ins.index(users[-1]) < next(i for i, x in enumerate(ins) if x.startswith("CMD"))
    assert any("chmod -R a-w /app" in i for i in ins)


def test_docker_healthcheck_uses_the_health_endpoint_and_fails_on_503(dockerfile):
    check = next(i for i in instructions(dockerfile) if i.startswith("HEALTHCHECK"))
    assert "/health" in check and "urlopen" in check and "status == 200" in check and "--start-period" in check


def test_docker_image_does_not_train_and_installs_pinned_dependencies(dockerfile):
    run = " ".join(i for i in instructions(dockerfile) if i.startswith(("RUN", "CMD")))
    assert "train_model" not in run and "-c constraints.txt" in run
    assert "python -m app.ml.artifacts" in run
    for env in ("PLACEMENT_STRICT_STARTUP=1", "PYTHONDONTWRITEBYTECODE=1"):
        assert env in dockerfile
    assert "exec uvicorn app.main:app" in dockerfile and "${PORT:-8000}" in dockerfile
    assert not any(i.startswith("COPY . ") for i in instructions(dockerfile))


def test_docker_build_context_is_an_allow_list_without_data_tests_notebooks_or_secrets():
    rules = [line.strip() for line in (REPO_ROOT / ".dockerignore").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert rules[0] == "*"
    allowed = [r[1:] for r in rules if r.startswith("!")]
    excluded = [r for r in rules if not r.startswith("!") and r != "*"]

    def included(path: str) -> bool:
        if any(path == e.rstrip("/") or path.startswith(e.rstrip("/") + "/") or e.lstrip("*/") in path for e in excluded if "*" not in e):
            return False
        if "node_modules" in path or "__pycache__" in path or path.endswith(".pyc"):
            return False
        return any(path == a or path.startswith(a.rstrip("/") + "/") for a in allowed)

    files = [
        p.relative_to(REPO_ROOT).as_posix()
        for p in REPO_ROOT.rglob("*")
        if p.is_file() and ".git/" not in p.as_posix() and "node_modules" not in p.parts
    ]
    sent = sorted(f for f in files if included(f))
    assert {
        "backend/requirements.txt",
        "backend/constraints.txt",
        "backend/artifacts/metadata.json",
        "backend/artifacts/placement_full.joblib",
        "backend/artifacts/placement_early.joblib",
        "frontend/package.json",
        "frontend/index.html",
    } <= set(sent)
    for forbidden in (
        "data/student_performance_dataset.csv",
        "notebooks/Placement_Analysis.ipynb",
        "backend/training/train_model.py",
        "backend/training/fairness_audit.py",
        ".env",
    ):
        assert forbidden not in sent
    assert not any(f.startswith(("backend/tests/", "docs/", "scripts/", ".github/", "frontend/tests/")) for f in sent)


def test_render_blueprint_uses_the_docker_image_and_the_honest_health_endpoint():
    spec = yaml.safe_load((REPO_ROOT / "render.yaml").read_text())
    service = spec["services"][0]
    assert service["runtime"] == "docker" and service["healthCheckPath"] == "/health"
    assert "buildCommand" not in service and "train" not in (REPO_ROOT / "render.yaml").read_text().lower().replace("trains", "").replace("never trains", "")
    assert "https://" not in (REPO_ROOT / "render.yaml").read_text()


def workflow(name):
    return yaml.safe_load((REPO_ROOT / ".github" / "workflows" / name).read_text())


def run_steps(job):
    return " ".join(step.get("run", "") for step in job["steps"])


def test_ci_lints_tests_and_builds_the_image_without_retraining():
    ci = workflow("ci.yml")
    assert {"lint", "test", "frontend", "docker"} <= set(ci["jobs"])
    everything = " ".join(run_steps(j) for j in ci["jobs"].values())
    assert "train_model" not in everything
    assert "ruff check" in run_steps(ci["jobs"]["lint"]) and "pytest" in run_steps(ci["jobs"]["test"])
    assert "app.ml.artifacts" in run_steps(ci["jobs"]["test"])
    docker = run_steps(ci["jobs"]["docker"])
    assert "docker build" in docker and "smoke_test.py" in docker and "--read-only" in docker and "artifacts_missing" in docker
    assert ci["jobs"]["docker"]["needs"] == ["lint", "test", "frontend"]
    assert "npm" in run_steps(ci["jobs"]["frontend"]) and "test" in run_steps(ci["jobs"]["frontend"])
    for job in ("lint", "test"):
        assert "-c backend/constraints.txt" in run_steps(ci["jobs"][job])


def test_retraining_is_a_separate_manual_workflow():
    retrain = workflow("retrain.yml")
    assert list(retrain[True if True in retrain else "on"]) == ["workflow_dispatch"]
    steps = run_steps(retrain["jobs"]["retrain"])
    assert "train_model.py --models-dir" in steps and "app.ml.artifacts" in steps


def test_smoke_test_script_compiles():
    py_compile.compile(str(REPO_ROOT / "scripts" / "smoke_test.py"), doraise=True)


def test_operations_guide_documents_every_error_code_and_the_regeneration_command():
    guide = (REPO_ROOT / "docs" / "reports" / "OPERATIONS.md").read_text()
    codes = set(
        re.findall(
            r'ArtifactError\(\s*"([a-z_]+)"',
            (BACKEND_DIR / "app" / "ml" / "artifacts.py").read_text()
            + "\n"
            + (BACKEND_DIR / "app" / "ml" / "thresholds.py").read_text(),
        )
    )
    assert len(codes) >= 8
    for code in codes:
        assert f"`{code}`" in guide, f"error code {code} is not documented"
    for must in ("train_model.py", "constraints.txt", "PLACEMENT_STRICT_STARTUP", "PLACEMENT_MODELS_DIR", "/ready", "synthetic"):
        assert must in guide


@pytest.mark.skipif(shutil.which("docker") is None, reason="Docker is not available in this environment")
def test_docker_image_builds_and_serves():
    tag = "placement-test"
    subprocess.run(["docker", "build", "-t", tag, str(REPO_ROOT)], check=True)
    try:
        assert (
            subprocess.run(["docker", "run", "--rm", "--entrypoint", "id", tag, "-u"], capture_output=True, text=True, check=True)
            .stdout.strip()
            != "0"
        )
        cid = subprocess.run(
            ["docker", "run", "-d", "--read-only", "-p", "127.0.0.1::8000", tag],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        try:
            port = subprocess.run(["docker", "port", cid, "8000"], capture_output=True, text=True, check=True).stdout.split(":")[-1].strip()
            subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "smoke_test.py"), f"http://127.0.0.1:{port}", "--wait", "60"],
                check=True,
            )
        finally:
            subprocess.run(["docker", "rm", "-f", cid], capture_output=True)
        bad = subprocess.run(
            ["docker", "run", "--rm", "-e", "PLACEMENT_MODELS_DIR=/nonexistent", tag],
            capture_output=True,
            text=True,
        )
        assert bad.returncode != 0 and "artifacts_missing" in bad.stdout + bad.stderr
    finally:
        subprocess.run(["docker", "rmi", "-f", tag], capture_output=True)
