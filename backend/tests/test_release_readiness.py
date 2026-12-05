"""Release readiness: real links, README accuracy and freshness, deployment honesty, notebook state, continuity."""

import importlib.util
import json
import re
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
GITHUB = "https://github.com/Manassahu01/Student_placement_Prediction_app"
RENDER = "https://student-placement-prediction-app.onrender.com/"


def _read_docs():
    return {
        p.relative_to(REPO_ROOT / "docs").as_posix(): p.read_text(encoding="utf-8")
        for p in sorted((REPO_ROOT / "docs").rglob("*.md"))
    }


def slug(heading: str) -> str:
    text = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return text.replace(" ", "-")


def all_urls():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    frontend_src = "\n".join(
        p.read_text(encoding="utf-8")
        for p in sorted((REPO_ROOT / "frontend" / "src").rglob("*.tsx"))
    )
    texts = {"README.md": readme, "frontend/src": frontend_src, **{f"docs/{k}": v for k, v in _read_docs().items()}}
    for name, text in texts.items():
        for url in re.findall(r"https?://[^\s)\"'<>`\\]+", text):
            yield name, url.rstrip(".,;")


def test_every_link_is_the_real_repository_the_intended_render_url_or_a_known_external_host():
    allowed_prefixes = (
        GITHUB,
        RENDER.rstrip("/"),
        "http://127.0.0.1",
        "http://localhost",
        "https://fonts.googleapis.com",
        "https://fonts.gstatic.com",
        "https://docs.pytest.org",
        "https://www.postgresql.org/docs/",
        "https://developer.mozilla.org/en-US/docs/",
        "https://carbondesignsystem.com/",
        "http://www.w3.org/2000/svg",
        "https://ai.google.dev",
        "https://aistudio.google.com",
        "https://console.groq.com",
        "https://docs.tavily.com",
        "https://app.tavily.com",
        "https://tavily.com",
    )
    offenders = [(n, u) for n, u in all_urls() if not u.startswith(allowed_prefixes)]
    assert not offenders, offenders
    assert any(u.startswith(GITHUB) for _, u in all_urls()) and any(u.startswith(RENDER.rstrip("/")) for _, u in all_urls())


def test_no_placeholder_urls_or_names_remain_anywhere_user_facing():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    frontend_html = (REPO_ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    pattern = re.compile(r"YOUR-USERNAME|YOUR-APP|your-name|<username>|example\.com|lorem ipsum|TODO|FIXME", re.I)
    for name, text in {"README.md": readme, "frontend/index.html": frontend_html, **_read_docs()}.items():
        assert not pattern.search(text), f"{name}: {pattern.search(text).group(0)}"
    for path in (REPO_ROOT / "render.yaml", REPO_ROOT / "Dockerfile", REPO_ROOT / "pyproject.toml"):
        assert not pattern.search(path.read_text()), path.name


def test_relative_links_and_anchors_in_the_readme_and_docs_resolve():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    headings = {slug(m.group(1)) for m in re.finditer(r"^#{1,6} (.+)$", readme, re.M)}
    for name, text in {"README.md": readme, **{f"docs/{k}": v for k, v in _read_docs().items()}}.items():
        base = REPO_ROOT if name == "README.md" else (REPO_ROOT / "docs" / name.removeprefix("docs/")).parent
        for target in re.findall(r"\]\(([^)\s]+)\)", text):
            if target.startswith(("http", "mailto:")):
                continue
            if target.startswith("#"):
                if name == "README.md":
                    assert target[1:] in headings, f"README anchor {target}"
                continue
            assert (base / target.split("#")[0]).exists(), f"{name}: broken link {target}"


def test_images_referenced_by_the_readme_exist():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for target in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", readme):
        assert (REPO_ROOT / target).is_file(), target


def test_readme_covers_the_required_sections_in_order():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    wanted = [
        "Overview", "Key features", "Architecture", "Technology stack", "Dataset, provenance and limits", "Data cleaning",
        "Full model and early-warning model", "Model comparison and evaluation methodology", "Performance and uncertainty",
        "Calibration and threshold", "Fairness analysis and its limits", "Explanations: local sensitivity, not causation", "API",
        "Local installation", "Model training", "Testing and reproducibility", "Docker", "Deployment status", "Known limitations and future work",
    ]
    found = [m.group(1) for m in re.finditer(r"^## \d+\. (.+)$", readme, re.M)]
    assert [f for f in found if f in wanted] == wanted, found


def test_generated_readme_blocks_are_up_to_date_with_the_saved_reports_and_the_api():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location("update_readme", REPO_ROOT / "scripts" / "update_readme.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.render(readme) == readme, "README numbers or API examples are stale: run `python scripts/update_readme.py`"


def test_readme_numbers_match_the_evaluation_report():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    report = json.loads((BACKEND_DIR / "artifacts" / "evaluation_report.json").read_text())["variants"]
    for variant in ("full", "early"):
        d = report[variant]["test"]["deployed"]
        assert f"{d['accuracy']['estimate'] * 100:.1f}%" in readme and f"{d['roc_auc']['estimate']:.3f}" in readme
        lo, hi = d["roc_auc"]["ci95"]
        assert f"{lo:.3f} to {hi:.3f}" in readme


def test_readme_discloses_the_synthetic_data_status_and_the_limits_up_front():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    top = readme[:1400].lower()
    for must in ("synthetic", "origin", "real decisions"):
        assert must in top
    for must in ("not validated for use before exams", "not causal", "not additive", "never a model input", "no real-world validation"):
        assert must in readme.lower().replace("**", ""), must
    assert "not exact shapley" in readme.lower().replace("**", "")


def test_readme_does_not_claim_a_deployment_or_ci_status_it_cannot_support():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    lowered = readme.lower()
    for forbidden in ("successfully deployed", "is live and", "currently running the latest", "ci passing", "build passing", "badge.svg", "100% uptime"):
        assert forbidden not in lowered, forbidden
    assert "Nothing here claims a successful deployment" in readme
    assert "may still contain an earlier version" in readme


def test_readme_commands_refer_to_files_that_exist_and_use_the_pinned_install():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for rel in set(re.findall(r"(?:python|node) (scripts/[a-z_]+\.py|backend/training/[a-z_]+\.py)", readme)):
        assert (REPO_ROOT / rel).is_file(), rel
    for line in re.findall(r"pip install[^\n`]*", readme):
        assert "constraints.txt" in line, line
    assert "python -m app.ml.artifacts" in readme and "train_model.py" in readme


def test_frontend_has_no_hard_coded_metrics_or_stale_model_claims():
    src_text = re.sub(
        r"\s+",
        " ",
        "\n".join(p.read_text(encoding="utf-8") for p in sorted((REPO_ROOT / "frontend" / "src").rglob("*.ts*"))),
    )
    assert not re.search(r"\b8[0-9]\.\d%|\b0\.9\d{2}\b", src_text), "metrics must come from /model-info"
    assert not re.search(r"decision tree|tree split", src_text, re.I)
    for must in ("synthetic", "not causes", "do not add up exactly", "Notices about this input", "not a validated out-of-distribution detector"):
        assert must in src_text, must
    pred_svc = (REPO_ROOT / "frontend" / "src" / "services" / "predictionService.ts").read_text(encoding="utf-8")
    assert "gender" not in re.findall(r"REQUEST_ORDER\s*=\s*\[[^\]]*\]", pred_svc, re.S)[0]


def test_notebook_is_executed_clean_and_discloses_limits():
    nb = json.loads((REPO_ROOT / "notebooks" / "Placement_Analysis.ipynb").read_text(encoding="utf-8"))
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    assert code and all(c.get("execution_count") for c in code), "notebook has unexecuted code cells"
    assert not [o for c in code for o in c.get("outputs", []) if o["output_type"] == "error"]
    assert nb["metadata"]["kernelspec"]["name"] == "python3"
    text = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "markdown")
    for must in ("Synthetic demo data", "How to run this notebook", "requirements-notebook.txt", "Change kernel", "not fully locked", "None of it is evidence"):
        assert must in text, must
    assert not re.search(r"decision tree (was|is) (the )?(best|selected|winner)", text, re.I)
    out = "".join("".join(o.get("text", "")) for c in code for o in c.get("outputs", []) if o["output_type"] == "stream")
    assert "Traceback" not in out


def test_documents_and_reports_from_earlier_phases_are_still_present():
    docs = _read_docs()
    for doc in (
        "reports/DATASET_CARD.md", "reports/FEATURE_TIMING.md", "reports/DATA_CLEANING_POLICY.md",
        "reports/MISSINGNESS_AND_REDUNDANCY.md", "reports/MODEL_EVALUATION.md", "reports/THRESHOLD_ANALYSIS.md",
        "reports/FAIRNESS_AUDIT.md", "reports/BRANCH_REVIEW.md", "reports/EXPLANATION_METHOD.md",
        "reports/OPERATIONS.md", "reports/DEPLOYMENT_CHECKLIST.md", "reports/CLAIMS_VS_EVIDENCE.md",
    ):
        assert doc in docs, doc
    for f in (
        "backend/artifacts/evaluation_report.json", "backend/artifacts/fairness_report.json",
        "data/data_audit_results.json", "docs/reports/assets/calibration.png",
        "docs/reports/assets/fairness_intervals.png", ".gitattributes",
        "scripts/smoke_test.py", "scripts/update_readme.py",
    ):
        assert (REPO_ROOT / f).is_file(), f
    assert "*.joblib binary" in (REPO_ROOT / ".gitattributes").read_text()


def test_claims_document_marks_unverified_items_explicitly():
    text = _read_docs()["reports/CLAIMS_VS_EVIDENCE.md"]
    assert text.count("Not verified") >= 4 and "Verified" in text
    for must in ("Docker", "Render", "GitHub Actions", "Python 3.11"):
        assert must in text
