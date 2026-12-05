"""Keep the README's numbers and API examples tied to the saved reports and the running code.

    python scripts/update_readme.py            # rewrite the generated blocks in docs/reports/GENERATED_MODEL_SUMMARY.md
    python scripts/update_readme.py --check    # exit 1 if docs/reports/GENERATED_MODEL_SUMMARY.md is out of date (used by the tests)

Only text between  <!-- BEGIN:name -->  and  <!-- END:name -->  is generated; everything else is hand-written.
Sources: models/evaluation_report.json, models/fairness_report.json, models/metadata.json and the real API
(called in-process with a fixed example student). Nothing here invents a number.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

README = ROOT / "docs" / "reports" / "GENERATED_MODEL_SUMMARY.md"
STUDENT = {"branch": "CSE", "study_hours": 5.5, "attendance": 85, "sleep_hours": 7, "internet_usage": 3,
           "assignments_completed": 8, "previous_score": 78, "extracurricular": "Yes", "exam_score": 82}
NOTICE_STUDENT = {**STUDENT, "branch": "Law", "study_hours": 12, "sleep_hours": 12, "internet_usage": 12}

pct = lambda x, d=1: f"{x * 100:.{d}f}%"  # noqa: E731


def load(name):
    return json.loads((BACKEND_DIR / "artifacts" / name).read_text(encoding="utf-8"))


def interval(block, kind):
    lo, hi = block["ci95"]
    return f"{pct(lo)} to {pct(hi)}" if kind == "pct" else f"{lo:.3f} to {hi:.3f}"


def cell(block, kind):
    est = block["estimate"]
    return f"{pct(est)} ({interval(block, kind)})" if kind == "pct" else f"{est:.3f} ({interval(block, kind)})"


# ----------------------------------------------------------------------------------- blocks
def results(ev, meta):
    F, E = ev["variants"]["full"], ev["variants"]["early"]
    cfg = F["config"]
    lines = [
        f"Every model family received the **same tuning budget** ({cfg['n_configs']} configurations, scored with {cfg['n_splits']}-fold cross-validation repeated {cfg['n_repeats']} times on the **training rows only**) "
        "and the family with the lowest cross-validated log loss was selected. The untouched 20% test split (1,990 students) was scored once, afterwards. "
        "Intervals are 95% bootstrap intervals over test students: they describe sampling noise in this one split of a synthetic file, not variation across cohorts, retraining runs or real populations.",
        "", "**Model families, full model** (test metrics at the default 0.50 threshold):", "",
        "| Model family | Configurations tried | CV log loss (lower is better) | Test accuracy (95% CI) | Test ROC-AUC (95% CI) |", "|---|---|---|---|---|"]
    for r in F["selection"]["rows"]:
        t = F["test"]["families_at_default_threshold"][r["model"]]
        name = f"**{r['model']}** (selected)" if r["selected"] else r["model"]
        lines.append(f"| {name} | {r['configs_evaluated']} of {r['space_size']} | {r['cv_log_loss']:.4f} | {cell(t['accuracy'], 'pct')} | {cell(t['roc_auc'], 'num')} |")
    worst_p = max(r["paired_vs_selected"]["log_loss"]["p"] for V in (F, E) for r in V["selection"]["rows"] if not r["selected"])
    lines += ["", f"On cross-validation the selected family is better than every other family on log loss in both models (corrected paired p at most {worst_p:.3f}; folds overlap, so this is approximate). "
              "On the test split the accuracy intervals of the families overlap heavily, so differences of about a point in accuracy or AUC should not be read as one model being meaningfully better.",
              "", "**Deployed models on the test split** (decision threshold " + f"{F['test']['deployed']['threshold']:.2f}" + ", Placed = positive class):", "",
              "| Metric | Full model | Early-warning model (no exam score) |", "|---|---|---|"]
    rows = [("Accuracy", "accuracy", "pct"), ("Balanced accuracy", "balanced_accuracy", "pct"), ("Precision", "precision", "pct"), ("Recall (true-positive rate)", "recall", "pct"),
            ("Specificity", "specificity", "pct"), ("F1", "f1", "num"), ("ROC-AUC", "roc_auc", "num"), ("Average precision (PR-AUC)", "average_precision", "num"),
            ("Brier score (lower is better)", "brier", "num"), ("Log loss (lower is better)", "log_loss", "num")]
    for label, key, kind in rows:
        lines.append(f"| {label} | {cell(F['test']['deployed'][key], kind)} | {cell(E['test']['deployed'][key], kind)} |")
    cf, ce = F["test"]["deployed"]["confusion"], E["test"]["deployed"]["confusion"]
    lines += [f"| Confusion matrix (TN / FP / FN / TP) | {cf['tn']} / {cf['fp']} / {cf['fn']} / {cf['tp']} | {ce['tn']} / {ce['fp']} / {ce['fn']} / {ce['tp']} |", "",
              f"The early-warning model is about {(F['test']['deployed']['accuracy']['estimate'] - E['test']['deployed']['accuracy']['estimate']) * 100:.1f} points less accurate on this split. "
              "That only shows it can run without an exam score on this synthetic file. It is **not** evidence that students can be flagged before exams, because the dataset does not say when the other inputs are recorded."]
    return "\n".join(lines)


def calibration(ev, meta):
    out = ["| | Full model | Early-warning model |", "|---|---|---|"]
    F, E = ev["variants"]["full"], ev["variants"]["early"]
    d = {k: V["test"]["deployed"] for k, V in (("f", F), ("e", E))}
    out.append(f"| Calibration method adopted | {F['calibration']['decision']} | {E['calibration']['decision']} |")
    out.append(f"| ECE, 10 equal-frequency bins (noise-only level) | {d['f']['ece']['estimate']:.3f} ({d['f']['ece_perfect_calibration']['mean']:.3f}) | {d['e']['ece']['estimate']:.3f} ({d['e']['ece_perfect_calibration']['mean']:.3f}) |")
    out.append(f"| Brier score vs always predicting the placed rate | {d['f']['brier']['estimate']:.3f} vs {d['f']['prevalence_reference']['brier']:.3f} | {d['e']['brier']['estimate']:.3f} vs {d['e']['prevalence_reference']['brier']:.3f} |")
    t = {k: V["threshold"] for k, V in (("f", F), ("e", E))}
    out += ["", "Sigmoid and isotonic calibration were tested with cross-fitting on the training rows; neither met the pre-specified rule (a corrected-significant log-loss gain and a lower ECE), so **no calibrator is used**. "
            "Calibration looks good on this synthetic file (reliability diagram: `docs/reports/assets/calibration.png`), which says nothing about real students.", "",
            f"**Decision threshold:** {t['f']['value']:.2f} (full) and {t['e']['value']:.2f} (early). It is chosen on training out-of-fold predictions only, by balanced accuracy (a cost-neutral criterion), and 0.50 is kept unless another value beats it by more than one standard error. "
            f"Here the best grid value ({t['f']['best_grid_threshold']:.2f}) improved balanced accuracy by {t['f']['improvement_over_default'] * 100:.2f} points against a standard error of {t['f']['standard_error'] * 100:.2f}, so 0.50 stayed. "
            "No costs of false positives or false negatives were specified, so no threshold is claimed optimal; the trade-offs across thresholds are in [`docs/reports/THRESHOLD_ANALYSIS.md`](docs/reports/THRESHOLD_ANALYSIS.md). "
            "It is stored in the model metadata and can be overridden with `PLACEMENT_THRESHOLD`."]
    return "\n".join(out)


def fairness(fr, meta):
    F = fr["variants"]["full"]
    sg = lambda x: f"{x * 100:+.1f}"  # noqa: E731
    gt = {c["metric"]: c for c in F["held_out_test"]["gender"]["comparisons"]}["true_positive_rate"]
    go = {c["metric"]: c for c in F["training_out_of_fold"]["gender"]["comparisons"]}["true_positive_rate"]
    oof = F["training_out_of_fold"]
    bg = [g for g in oof["branch"]["groups"] if g["status"] == "adequate"]
    lo = min(bg, key=lambda g: g["true_positive_rate"]["estimate"])
    hi = max(bg, key=lambda g: g["true_positive_rate"]["estimate"])
    bl = min(bg, key=lambda g: g["actual_placed_rate"]["estimate"])
    bh = max(bg, key=lambda g: g["actual_placed_rate"]["estimate"])
    ab = F["branch_review"]["ablation_training_cv"]["delta_log_loss_without_minus_with"]
    sens = F["branch_review"]["deployed_model_sensitivity"]
    unk = next(g for g in F["held_out_test"]["branch"]["groups"] if g["group"] == "UNKNOWN")
    return "\n".join([
        f"* **Gender is never a model input**; it is used only to slice results offline. On the held-out test split the gender gap in true-positive rate is {sg(gt['difference'])} points ({sg(gt['ci95'][0])} to {sg(gt['ci95'][1])}); "
        f"on the {oof['n']:,} out-of-fold training rows it is {sg(go['difference'])} ({sg(go['ci95'][0])} to {sg(go['ci95'][1])}). The intervals include zero, so the data cannot distinguish a gap from sampling noise. That is not evidence of fairness either.",
        f"* **Branch is a model input and a potential proxy for unequal opportunity.** On the out-of-fold rows the true-positive rate ranges from {pct(lo['true_positive_rate']['estimate'])} ({lo['group']}) to {pct(hi['true_positive_rate']['estimate'])} ({hi['group']}), "
        f"and placed rates differ by branch ({pct(bl['actual_placed_rate']['estimate'])} to {pct(bh['actual_placed_rate']['estimate'])}). Removing branch would cost {ab['mean']:+.4f} held-out log loss and would shift errors between groups rather than remove them; "
        f"{pct(sens['students_whose_decision_flips_under_some_branch'])} of test students would receive a different label under some other branch. It was kept and documented, not silently removed or constrained.",
        f"* Rates carry Wilson intervals; groups with fewer than 30 (or 100) students, placed students or not-placed students are flagged and not interpreted (for example UNKNOWN branch: {unk['n']} test students). No intersectional analysis is possible with groups this small.",
        "* Everything above describes a synthetic file; none of it is evidence about the fairness of any real selection process. Details: [`docs/reports/FAIRNESS_AUDIT.md`](docs/reports/FAIRNESS_AUDIT.md), [`docs/reports/BRANCH_REVIEW.md`](docs/reports/BRANCH_REVIEW.md)."])


def explanations(fr, meta):
    E = fr["variants"]["full"]["explanation_review"]
    a, s = E["sum_of_all_impacts_minus_total_change_points"], E["served_vs_exact_shapley_abs_difference_points"]
    return (f"The reference student is a single synthetic profile (median numeric inputs, the most common branch and extracurricular answer) whose predicted probability is {pct(E['reference_probability'])} in the full model. "
            f"Across {E['n_students']} test students the nine per-input values differ from the total difference to the reference by {a['mean']:.1f} points on average (95th percentile {a['p95']:.1f}, maximum {a['max']:.1f}), so they are **not additive**. "
            f"Compared with exact Shapley values against the same reference, the mean absolute difference per input is {s['mean']:.2f} points, the most influential input matches for {pct(E['top_feature_agrees_share'], 0)} of students, and the signs agree for {pct(E['sign_agreement_share'], 0)} of inputs worth at least one point. "
            "Method and caveats: [`docs/reports/EXPLANATION_METHOD.md`](docs/reports/EXPLANATION_METHOD.md).")


def api_examples(ev, meta):
    from fastapi.testclient import TestClient

    from app import main as service
    up, down = TestClient(service.app), TestClient(service.create_app("/nonexistent-models-directory"))
    j = lambda o: json.dumps(o, indent=2)  # noqa: E731
    body = json.dumps(STUDENT)
    notice = up.post("/predict", json=NOTICE_STUDENT).json()
    return "\n".join([
        "**Health and readiness** (`/live` is liveness only; `/ready` and `/health` return `503` when the models are not loaded and validated):", "",
        "```bash", "curl -s http://127.0.0.1:8000/ready", "```", "", "```json", j(up.get("/ready").json()), "```", "",
        "**Prediction** (omit `exam_score` to use the early-warning model; `student_id` and `gender` are accepted but ignored):", "",
        "```bash", "curl -s -X POST http://127.0.0.1:8000/predict \\", "  -H 'Content-Type: application/json' \\", f"  -d '{body}'", "```", "",
        "<details><summary>Response (full model; real output of this repository's code)</summary>", "", "```json", j(up.post("/predict", json=STUDENT).json()), "```", "", "</details>", "",
        "**Notices for valid but unusual input** (excerpt of the response for an unrecognised branch, 36 hours of daily activity and an unusual combination; notices are informational and are not a reliability score):", "",
        "```json", j({"warnings": notice["warnings"]}), "```", "",
        "**Invalid input** (`422`; the submitted values are never echoed back):", "", "```json", j(up.post("/predict", json={**STUDENT, "study_hours": 99}).json()), "```", "",
        "**Models unavailable** (`503`; what the service answers if the artifacts are missing or incompatible):", "", "```json", j(down.get("/health").json()), "```"])


BLOCKS = {"results": lambda ev, fr, meta: results(ev, meta), "calibration": lambda ev, fr, meta: calibration(ev, meta),
          "fairness": lambda ev, fr, meta: fairness(fr, meta), "explanations": lambda ev, fr, meta: explanations(fr, meta),
          "api": lambda ev, fr, meta: api_examples(ev, meta)}


def render(text: str) -> str:
    ev, fr, meta = load("evaluation_report.json"), load("fairness_report.json"), load("metadata.json")
    for name, build in BLOCKS.items():
        pattern = re.compile(rf"(<!-- BEGIN:{name} -->)(.*?)(<!-- END:{name} -->)", re.S)
        if not pattern.search(text):
            raise SystemExit(f"docs/reports/GENERATED_MODEL_SUMMARY.md has no generated block named '{name}'")
        content = build(ev, fr, meta).replace("](docs/reports/", "](")   # paths are relative to the report
        text = pattern.sub(lambda m, content=content: f"{m.group(1)}\n{content}\n{m.group(3)}", text)
    return text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    current = README.read_text(encoding="utf-8")
    updated = render(current)
    if args.check:
        if updated != current:
            print("docs/reports/GENERATED_MODEL_SUMMARY.md is out of date: run `python scripts/update_readme.py`", file=sys.stderr)
            raise SystemExit(1)
        print("docs/reports/GENERATED_MODEL_SUMMARY.md is up to date")
        return
    README.write_text(updated, encoding="utf-8")
    print("docs/reports/GENERATED_MODEL_SUMMARY.md generated blocks updated")


if __name__ == "__main__":
    main()
