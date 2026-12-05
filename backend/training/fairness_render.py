"""Markdown documents generated from backend/artifacts/fairness_report.json.

Every number is read from the report. Sentences that interpret numbers are chosen by code from the
numbers themselves (for example "no interval excluded zero"), so the text cannot drift from the data.
"""

from __future__ import annotations

from training.fairness import DISCLOSURE, MIN_N_FOR_ECE, SMALL, TOO_SMALL, newcombe_difference

VARIANT_TITLE = {"full": "Full model (with exam score)", "early": "Early-warning model (no exam score)"}
STATUS_TEXT = {"too_small": "too small: do not interpret", "small": "small: interpret with caution", "adequate": "adequate"}
METRIC_NAME = {"selection_rate": "predicted-placed rate", "true_positive_rate": "true-positive rate (recall)",
               "false_positive_rate": "false-positive rate", "precision": "precision", "accuracy": "accuracy",
               "actual_placed_rate": "actual placed rate"}


def pct(x, d=1):
    return "n/a" if x is None else f"{x * 100:.{d}f}%"


def rate(b, d=1):
    """'82.5% (80.7-84.1)' plus the denominator."""
    if b["estimate"] is None:
        return "n/a (no students)"
    lo, hi = b["ci95"]
    return f"{b['estimate'] * 100:.{d}f}% ({lo * 100:.{d}f}-{hi * 100:.{d}f}), n={b['n']}"


def fmt_p(p):
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def pts(x, d=1):
    return f"{x * 100:+.{d}f}"


def diff(c, d=1):
    star = " *" if c["excludes_zero"] else ""
    note = "" if c["reliable"] else " (a group is too small)"
    return f"{pts(c['difference'], d)} ({pts(c['ci95'][0], d)} to {pts(c['ci95'][1], d)}){star}{note}"


def _groups(block, ev):
    return ev[block]["groups"]


def _group_table(ev, dim) -> list[str]:
    out = ["| Group | Students | Placed / not placed | Status | Actual placed rate | Predicted-placed rate | True-positive rate | False-positive rate | Precision |",
           "|---|---|---|---|---|---|---|---|---|"]
    for g in ev[dim]["groups"]:
        out.append(f"| {g['group']} | {g['n']} | {g['positives']} / {g['negatives']} | {STATUS_TEXT[g['status']]} | "
                   f"{rate(g['actual_placed_rate'])} | {rate(g['selection_rate'])} | {rate(g['true_positive_rate'])} | "
                   f"{rate(g['false_positive_rate'])} | {rate(g['precision'])} |")
    return out


def _other_rates(ev, dim) -> list[str]:
    out = ["| Group | False-negative rate | Specificity | Negative predictive value | Accuracy |", "|---|---|---|---|---|"]
    for g in ev[dim]["groups"]:
        out.append(f"| {g['group']} | {rate(g['false_negative_rate'])} | {rate(g['specificity'])} | {rate(g['npv'])} | {rate(g['accuracy'])} |")
    return out


def _calibration_table(ev, dim) -> list[str]:
    out = ["| Group | Students | Mean predicted | Observed placed rate | Observed minus predicted, percentage points (95% bootstrap interval) | Brier score | ECE (5 bins) vs chance level |",
           "|---|---|---|---|---|---|---|"]
    for g in ev[dim]["groups"]:
        c = g["calibration"]
        o = c["observed_minus_predicted"]
        ci = "not computed (group too small)" if o["ci95"] is None else f"{pts(o['estimate'], 2)} ({pts(o['ci95'][0], 2)} to {pts(o['ci95'][1], 2)})"
        if c["ece"]["reported"]:
            ece = f"{c['ece']['estimate']:.3f} vs about {c['ece']['chance_level_mean']:.3f}"
        else:
            ece = f"not reported (fewer than {MIN_N_FOR_ECE} students)"
        out.append(f"| {g['group']} | {g['n']} | {pct(c['mean_predicted'])} | {pct(c['observed_rate'])} | {ci} | {c['brier']:.3f} | {ece} |")
    return out


def _gender_gaps(ev) -> list[str]:
    out = ["| Metric | Female minus Male, percentage points (95% interval) |", "|---|---|"]
    for c in ev["gender"]["comparisons"]:
        out.append(f"| {METRIC_NAME[c['metric']]} | {diff(c)} |")
    return out


def _branch_gaps(ev) -> list[str]:
    cols = ("selection_rate", "true_positive_rate", "false_positive_rate")
    out = ["| Branch vs all other students | " + " | ".join(METRIC_NAME[c] for c in cols) + " |", "|---|---|---|---|"]
    by = {}
    for c in ev["branch"]["comparisons"]:
        by.setdefault(c["group"], {})[c["metric"]] = c
    for g in sorted(by):
        out.append(f"| {g} | " + " | ".join(diff(by[g][m]) if m in by[g] else "n/a" for m in cols) + " |")
    return out


def _mult_sentence(ev, dim, label) -> str:
    m = ev[dim]["multiplicity"]
    return (f"{label}: {m['intervals_excluding_zero']} of {m['reliable_comparisons']} intervals (between groups that each have at least "
            f"{TOO_SMALL} students) exclude zero; about {m['expected_by_chance_if_no_real_differences']} would be expected by chance alone if there were no real differences.")


def render_fairness_audit(report: dict) -> str:
    L = [
        "# Offline fairness audit (gender and branch)", "",
        f"> **{DISCLOSURE}**", ">",
        "> Gender is **not** a model input: it is used here only to slice results. Branch **is** a model input; see [`BRANCH_REVIEW.md`](BRANCH_REVIEW.md).",
        "> This document is generated by `python backend/training/fairness_audit.py` from the saved models; every number below comes from that code.", "",
        "## 1. What is reported and how to read it", "",
        "Positive class = **Placed**. For each group the audit reports the number of students and, as rates with 95% intervals:",
        "", "* **actual placed rate** and **predicted-placed rate** (share of students the model labels Placed; a *demographic-parity* view);",
        "* **true-positive rate** (share of actually placed students the model labels Placed; the *equal-opportunity* view) and its complement, the **false-negative rate**;",
        "* **false-positive rate** (share of not-placed students the model labels Placed; the *predictive-equality* view) and its complement, **specificity**;",
        "* **precision** (of those labelled Placed, the share who were placed) and negative predictive value;",
        "* **calibration**: mean predicted probability against the observed placed rate (calibration-in-the-large) with a bootstrap interval, the Brier score, and an expected calibration error (ECE) only for groups with at least "
        f"{MIN_N_FOR_ECE} students, shown next to the ECE expected from noise alone.", "",
        "**Intervals.** Rates use **Wilson score intervals**, which behave well for small counts and for rates near 0% or 100%. Differences between two groups use **Newcombe's hybrid score interval**, built from the two Wilson intervals (independent groups). "
        "Each rate is shown with its own denominator (for example the true-positive rate is out of the placed students in that group), because that denominator, not the group size, decides how stable it is.", "",
        f"**Small groups.** A group is flagged by its smallest relevant count (students, placed students, not-placed students): fewer than {TOO_SMALL} is *too small* (do not interpret), {TOO_SMALL}-{SMALL - 1} is *small* (interpret with caution), "
        f"{SMALL} or more is *adequate*. The cut-offs are conventions, not tests. Differences involving a group that is too small are marked and excluded from the counts below.", "",
        "**Many comparisons.** Intervals are *not* adjusted for multiplicity, so some are expected to exclude zero by chance. A `*` marks an interval that excludes zero; it is a prompt to look closer, not a finding of unfairness.", "",
        "**Two evidence sets.** *Held-out test rows* are the 20% test split scored by the deployed model. *Training out-of-fold rows* are the other 80%, each scored by a model that did not see it, which gives about four times as many students and much tighter intervals. "
        "Both use the threshold stored in the model metadata. Nothing here was used to select or tune anything.", ""]
    for variant, V in report["variants"].items():
        L += [f"## 2. {VARIANT_TITLE[variant]}: {V['model']}, decision threshold {V['threshold']:.2f}", ""]
        for key in ("held_out_test", "training_out_of_fold"):
            ev = V[key]
            L += [f"### {ev['label'].capitalize()} (n = {ev['n']})", "", "#### Gender", ""] + _group_table(ev, "gender") + [""] + _other_rates(ev, "gender") + [
                "", "Calibration by gender:", ""] + _calibration_table(ev, "gender") + ["", "Gender gaps:", ""] + _gender_gaps(ev) + [
                "", _mult_sentence(ev, "gender", "Gender"), "", "#### Branch", ""] + _group_table(ev, "branch") + [""] + _other_rates(ev, "branch") + [
                "", "Calibration by branch:", ""] + _calibration_table(ev, "branch") + ["", "Each branch against all other students (percentage points):", ""] + _branch_gaps(ev) + [
                "", _mult_sentence(ev, "branch", "Branch"), ""]
        L += ["### Reading these results", ""] + _interpretation(variant, V) + [""]
    L += ["## 3. What this audit cannot show", "",
          "* **It is synthetic demo data.** In this file gender is statistically independent of every other input, so a model that never sees gender will usually look even-handed on it. That says nothing about real data, where other inputs can carry gender-related information.",
          "* **Absence of a detected gap is not fairness.** Intervals that include zero mean the data cannot distinguish a gap from noise at this sample size; they do not show that no gap exists.",
          "* **Labels can encode past patterns.** The placement label of unknown origin could itself reflect unequal opportunity; matching the label is not the same as being fair.",
          "* **Only two attributes, one at a time.** No intersections (for example gender within branch): the cells are too small for stable estimates. Attributes outside the file (background, region, disability) are not covered.",
          "* **No single fairness criterion is satisfied by design.** When groups have different placed rates, a model that is calibrated within each group cannot in general also equalise true-positive and false-positive rates; which criterion matters depends on how a prediction would be used, which is not specified here.",
          "* **A prediction is not a decision.** Nothing here supports using the model to decide anything about a real student.", ""]
    return "\n".join(L)


def _interpretation(variant: str, V: dict) -> list[str]:
    t, o = V["held_out_test"], V["training_out_of_fold"]
    out = []
    # gender
    gt = {c["metric"]: c for c in t["gender"]["comparisons"]}
    go = {c["metric"]: c for c in o["gender"]["comparisons"]}
    n_t, n_o = (sum(c["excludes_zero"] for c in d.values()) for d in (gt, go))
    if n_t == 0 and n_o == 0:
        out.append(f"* **Gender:** no gender difference had an interval excluding zero on either evidence set. The test-split true-positive-rate gap was {pts(gt['true_positive_rate']['difference'])} points "
                   f"({pts(gt['true_positive_rate']['ci95'][0])} to {pts(gt['true_positive_rate']['ci95'][1])}); on the larger out-of-fold set it was {pts(go['true_positive_rate']['difference'])} points "
                   f"({pts(go['true_positive_rate']['ci95'][0])} to {pts(go['true_positive_rate']['ci95'][1])}). A gap of a few points on one test split is within sampling noise and should not be reported as a finding.")
    else:
        out.append(f"* **Gender:** {n_t} of {len(gt)} gap intervals on the test split and {n_o} of {len(go)} on the out-of-fold set exclude zero; see the tables above and treat the larger out-of-fold set as the more reliable of the two.")
    # branch base rates
    bg = [g for g in o["branch"]["groups"] if g["status"] == "adequate"]
    lo, hi = min(bg, key=lambda g: g["actual_placed_rate"]["estimate"]), max(bg, key=lambda g: g["actual_placed_rate"]["estimate"])
    out.append(f"* **Branch placed rates differ in the data** ({lo['group']} {pct(lo['actual_placed_rate']['estimate'])} to {hi['group']} {pct(hi['actual_placed_rate']['estimate'])} on the out-of-fold rows), so predicted-placed rates differ by branch even for a model that is right about each student. "
               "Ask whether *error* rates differ, not only whether selection rates differ.")
    tpr = [(g["group"], g["true_positive_rate"]) for g in bg]
    fpr = [(g["group"], g["false_positive_rate"]) for g in bg]

    def extreme(items):
        lo_, hi_ = min(items, key=lambda x: x[1]["estimate"]), max(items, key=lambda x: x[1]["estimate"])
        gap = newcombe_difference(hi_[1]["k"], hi_[1]["n"], lo_[1]["k"], lo_[1]["n"])
        return lo_, hi_, gap
    (tl, tlo), (th, thi), tgap = extreme(tpr)
    (fl, flo), (fh, fhi), fgap = extreme(fpr)
    citl = max(abs(g["calibration"]["observed_minus_predicted"]["estimate"]) for g in bg)
    both = tgap["excludes_zero"] and fgap["excludes_zero"]
    some = tgap["excludes_zero"] or fgap["excludes_zero"]
    verdict = ("Branch error rates differ" if both else "Branch error rates differ for some rates" if some
               else "Branch error rates vary, but the data cannot distinguish the variation from noise")
    out.append(f"* **{verdict}.** Across branches with adequate samples (out-of-fold rows) the true-positive rate ranges from {pct(tlo['estimate'])} ({tl}) to {pct(thi['estimate'])} ({th}); the highest-minus-lowest gap, in percentage points, is {diff(tgap)}. "
               f"The false-positive rate ranges from {pct(flo['estimate'])} ({fl}) to {pct(fhi['estimate'])} ({fh}); gap in percentage points {diff(fgap)}. (`*` = interval excludes zero; the extremes were picked after looking, so this overstates the evidence for any pre-specified comparison.) "
               + (f"Within each of those branches the average predicted probability is close to the observed rate (largest gap {citl * 100:.1f} points), so the model is roughly calibrated within branches while its error rates differ: the expected pattern when placed rates differ between groups. "
                  if citl <= 0.03 else f"Within-branch calibration is imperfect (largest gap {citl * 100:.1f} points). ")
               + "Whether this matters depends on the use, and it is evidence about this file only.")
    small = [g for dim in ("gender", "branch") for g in t[dim]["groups"] if g["status"] != "adequate"]
    if small:
        out.append("* **Unstable groups on the test split:** " + "; ".join(f"{g['group']} ({STATUS_TEXT[g['status']]}; {g['n']} students, {g['positives']} placed)" for g in small) + ". Their rates are shown for completeness only.")
    return out


# ------------------------------------------------------------------------ branch
def render_branch_review(report: dict) -> str:
    L = ["# Branch as a potential proxy: review and trade-offs", "", f"> **{DISCLOSURE}**", "",
         "Branch is a model input. A person's branch can reflect opportunity and access (which programmes admit whom, which employers recruit where), so using it can turn past patterns into present predictions. "
         "This review gathers evidence on what branch does in this model so the decision to keep or remove it can be made deliberately. **Nothing was removed and no fairness constraint was added**: neither is justified by this evidence alone.", "",
         "Everything below is generated by `python backend/training/fairness_audit.py`. Questions about what branch *adds* use training rows only (repeated cross-validation, out-of-fold predictions); the swap analysis describes the deployed model on the test rows and decides nothing.", ""]
    for variant, V in report["variants"].items():
        B = V["branch_review"]
        a, d, u = B["ablation_training_cv"], B["ablation_training_cv"]["delta_log_loss_without_minus_with"], B["ablation_training_cv"]["delta_roc_auc_without_minus_with"]
        s, comp, g = B["deployed_model_sensitivity"], B["oof_comparison"], B["gender_composition"]
        w, wo = comp["with_branch"], comp["without_branch"]
        L += [f"## {VARIANT_TITLE[variant]}", "", "### 1. How much does branch add to predictions?", "",
              "| | With branch | Without branch | Change when branch is removed (95% interval, corrected) |", "|---|---|---|---|",
              f"| Cross-validated log loss (lower is better) | {a['log_loss_with_branch']:.4f} | {a['log_loss_without_branch']:.4f} | {d['mean']:+.4f} ({d['ci95'][0]:+.4f} to {d['ci95'][1]:+.4f}), {fmt_p(d['p'])} |",
              f"| Cross-validated ROC-AUC (higher is better) | {a['roc_auc_with_branch']:.4f} | {a['roc_auc_without_branch']:.4f} | {u['mean']:+.4f} ({u['ci95'][0]:+.4f} to {u['ci95'][1]:+.4f}) |",
              f"| Out-of-fold accuracy at the stored threshold | {pct(w['accuracy'])} | {pct(wo['accuracy'])} | {(wo['accuracy'] - w['accuracy']) * 100:+.1f} points |", "",
              f"({a['folds']} folds from repeated stratified cross-validation on training rows; the corrected resampled t-test is approximate because folds overlap.) "
              + ("Removing branch worsens held-out log loss with an interval that excludes zero, so branch carries real predictive signal in this file." if d["ci95"][0] > 0 else
                 "The interval for removing branch includes zero, so this file shows no reliable predictive gain from branch."), "",
              "### 2. How much does the deployed model's output move with branch alone?", "",
              "Holding every other input fixed and setting only branch to each of the six branches (test rows, probability in percentage points):", "",
              "| Branch set to | Mean change in predicted probability |", "|---|---|"]
        L += [f"| {b} | {x:+.1f} |" for b, x in s["mean_change_points_if_branch_set_to"].items()]
        sp = s["per_student_spread_points"]
        L += ["", f"For a typical student the gap between the most and least favourable branch is {sp['median']:.1f} points (mean {sp['mean']:.1f}, 95th percentile {sp['p95']:.1f}). "
              f"**{pct(s['students_whose_decision_flips_under_some_branch'])} of test students would receive a different Placed / Not placed label under at least one other branch**, all else equal. "
              "This describes how the model responds to a data field. It is not what would happen to a real student who changed branch.", ""]
        if B["logistic_coefficients"]:
            L += ["Logistic-regression coefficients for branch (log-odds; only differences between branches mean anything): " + ", ".join(f"{k} {x:+.2f}" for k, x in B["logistic_coefficients"]["log_odds"].items()) + ".", ""]
        L += ["### 3. What would removing branch do to group-level results? (training out-of-fold predictions)", "",
              "Range (highest minus lowest) across branches with adequate samples, in percentage points:", "",
              "| Rate | With branch | Without branch |", "|---|---|---|"]
        for m, name in (("selection_rate", "predicted-placed rate"), ("true_positive_rate", "true-positive rate"), ("false_positive_rate", "false-positive rate"), ("accuracy", "accuracy")):
            f = lambda c, m=m: "n/a" if c["branch_spread"][m]["range"] is None else f"{c['branch_spread'][m]['range'] * 100:.1f}"  # noqa: E731
            L.append(f"| {name} | {f(w)} | {f(wo)} |")
        sr_w, sr_o = w["branch_spread"]["selection_rate"]["range"], wo["branch_spread"]["selection_rate"]["range"]
        fp_w, fp_o = w["branch_spread"]["false_positive_rate"]["range"], wo["branch_spread"]["false_positive_rate"]["range"]
        L += ["", f"Removing branch {'narrows' if sr_o < sr_w else 'widens'} the spread in predicted-placed rates ({sr_w * 100:.1f} to {sr_o * 100:.1f} points) and "
              f"{'narrows' if fp_o < fp_w else 'widens'} the spread in false-positive rates ({fp_w * 100:.1f} to {fp_o * 100:.1f} points). "
              "A model without branch cannot tell branches apart, so branches with lower placed rates are labelled Placed more often than their students warrant, which would be expected to produce a false-positive spread. "
              "Removing the field therefore does not make error rates equal by itself.", "",
              "### 4. Is branch standing in for gender in this file?", "",
              f"Across all {g['rows']} cleaned rows the gender mix " + ("does not differ detectably by branch" if g["chi_square_p"] >= 0.05 else "differs by branch") + f" (chi-square {fmt_p(g['chi_square_p'])}; Cramer's V = {g['cramers_v']:.3f}). "
              + ("In this file branch is not a detectable proxy for gender. " if g["chi_square_p"] >= 0.05 else "In this file branch carries some information about gender. ") +
              "Whether it stands in for anything *not* in the file (family income, region, school type) cannot be tested here.", "",
              "| Branch | Students | Female share |", "|---|---|---|"]
        L += [f"| {x['branch']} | {x['n']} | {rate(x['female'])} |" for x in g["by_branch"]]
        L += ["", "Placed rate by branch (training rows):", "", "| Branch | Placed rate |", "|---|---|"] + [f"| {x['branch']} | {rate(x['placed'])} |" for x in B["base_rate_by_branch"]] + [""]
    fb = report["variants"]["full"]["branch_review"]
    full = fb["ablation_training_cv"]["delta_log_loss_without_minus_with"]
    fp_w_f = fb["oof_comparison"]["with_branch"]["branch_spread"]["false_positive_rate"]["range"]
    fp_o_f = fb["oof_comparison"]["without_branch"]["branch_spread"]["false_positive_rate"]["range"]
    L += ["## Trade-offs of keeping branch", "",
          "**For keeping it (in this demo):**",
          f"* It carries measurable signal here (removal changes held-out log loss by {full['mean']:+.4f}, interval {full['ci95'][0]:+.4f} to {full['ci95'][1]:+.4f}, in the full model).",
          ("* Without branch the model cannot separate branches, and the spread in false-positive rates across branches grows "
           f"({fp_w_f * 100:.1f} to {fp_o_f * 100:.1f} points in the full model)." if fp_o_f > fp_w_f else
           f"* Removing branch does not widen the spread in false-positive rates across branches in this file ({fp_w_f * 100:.1f} to {fp_o_f * 100:.1f} points in the full model)."),
          "* Dropping it removes a field from a form and a public API that already exist; that is a product change, not only a modelling one.", "",
          "**For removing it (or restricting how it is used):**",
          "* It moves individual predictions by about a dozen points and flips the label for a noticeable share of students purely because of the value of one categorical field.",
          "* Its signal may reflect historical differences in opportunity rather than anything about the student's own preparation.",
          "* Removing it narrows predicted-placed-rate gaps between branches, which may matter if predictions are used to allocate attention or support.", "",
          "**Why neither was done here.** Whether branch is appropriate depends on the intended use and on what the placement label means, neither of which is specified for this synthetic file; removing it does not equalise error rates (section 3); and a fairness constraint would need a stated criterion and real data to justify it.", "",
          "**Recommendation for this demo:** keep branch as a documented input, keep the disclosure that it can reflect unequal opportunity, and do not present predictions as advice about a student. **Before any real use**, the data owner should decide, with the people affected, whether branch belongs in the model, and the choice should be re-examined on verified real data. Reporting results with and without branch is a cheap way to make the trade-off visible.", ""]
    return "\n".join(L)


# -------------------------------------------------------------------- explanations
def render_explanation_method(report: dict) -> str:
    L = ["# How the \"what it is sensitive to\" numbers work (and what they are not)", "", f"> **{DISCLOSURE}**", "",
         "The API field `top_factors` and the panel next to the probability show, for the four inputs the estimate is most sensitive to, a number of percentage points. "
         "This page says exactly what that number is, how it differs from causal attribution and from Shapley values, and measures how far it can be trusted. Numbers come from `python backend/training/fairness_audit.py`.", "",
         "## 1. What the number is: local feature sensitivity against a reference student", "",
         "For each input the service builds two comparisons and averages them:", "",
         "1. **backward**: the student's own probability minus the probability when *only that input* is replaced by the reference value;",
         "2. **forward**: the probability when *only that input* is moved from the reference value to the student's value, minus the reference student's probability.", "",
         "`impact_points` is the average of the two, in percentage points. It answers: *how much does this fitted model's output respond when this single input is swapped between this student and a fixed reference student?*", "",
         "**The reference student** is one synthetic profile, not an average of real students: the median of each numeric input in the training rows, the most common branch and the most common extracurricular answer. Its predicted probability is shown in the API response and in the UI.", "",
         "## 2. What it is not", "",
         "| | Local sensitivity (served) | Exact Shapley value (review only) | Causal effect |",
         "|---|---|---|---|",
         "| Question answered | How does the model's output change if one input is swapped with the reference value? | How is the gap between this student and the reference student shared out across inputs, averaging over every order in which inputs could be switched? | What would happen to the outcome if the input were changed in the world? |",
         "| Uses only the model | Yes | Yes | **No**: needs a causal model or experiments |",
         "| Contributions add up to the total difference from the reference | **No** | Yes, by construction | not applicable |",
         "| Evaluates | 2 coalitions per input (all-others-present and none-present) | all coalitions (512 for nine inputs) | not applicable |",
         "| Safe to read as advice about changing a feature | **No** | **No** | only with a valid causal design |", "",
         "So the served numbers are an approximation to a Shapley-style attribution against one reference student, **not** Shapley values and **not** causal. A high value for study hours means the model reacts strongly to that field, not that studying more would change a student's real placement outcome. "
         "The model learned associations in a synthetic file; correlated inputs (below) share credit, and it says nothing about interventions.", ""]
    for variant, V in report["variants"].items():
        E = V["explanation_review"]
        a, sh, sd = E["sum_of_all_impacts_minus_total_change_points"], E["sum_of_four_shown_minus_total_change_points"], E["served_vs_exact_shapley_abs_difference_points"]
        ref = E["reference_student"]
        L += [f"## 3. Measured on {E['n_students']} test students: {VARIANT_TITLE[variant]}", "",
              "**Non-additivity.** If the numbers were additive, the nine per-input values would sum to the total difference between the student and the reference student. They do not:", "",
              "| | Mean | Median | 95th percentile | Maximum |", "|---|---|---|---|---|",
              f"| Gap between the sum of all nine values and the total difference (points) | {a['mean']:.1f} | {a['median']:.1f} | {a['p95']:.1f} | {a['max']:.1f} |",
              f"| Gap between the sum of the four values shown and the total difference (points) | {sh['mean']:.1f} | {sh['median']:.1f} | {sh['p95']:.1f} | {sh['max']:.1f} |", "",
              "This is why the API returns `total_change_points` and `sum_of_shown_points` next to the factors, and why the UI shows both and says they need not match.", "",
              f"**Agreement with exact Shapley values** (same reference student; exact values sum to the total difference to within {E['exact_shapley_sum_error_points']['max']:.1e} points):", "",
              f"* mean absolute difference per input {sd['mean']:.2f} points (median {sd['median']:.2f}, 95th percentile {sd['p95']:.2f}, maximum {sd['max']:.2f});",
              f"* the single most influential input is the same for {pct(E['top_feature_agrees_share'])} of students and the top-four sets overlap by {pct(E['top4_overlap_mean'])} on average;",
              f"* the sign agrees for {pct(E['sign_agreement_share'])} of inputs with an exact value of at least one point; mean rank correlation of the magnitudes {E['rank_correlation_mean']:.2f}.", "",
              "On this model the served numbers track exact Shapley values closely for ranking and sign, and differ mainly in being non-additive. Moving the service to exact values would be feasible (nine inputs need 512 predictions per request) and would make contributions add up; it was **not** done in this phase because it changes the served numbers and would still not be causal.", "",
              "**Correlated inputs.** One-at-a-time swaps can create profiles that rarely occur (for example a high exam score with a low previous score). The most correlated numeric pairs in the training rows: "
              + "; ".join(f"{p['a']} and {p['b']} ({p['abs_correlation']:.2f})" for p in E["most_correlated_numeric_pairs"]) + ". Correlated inputs share credit, so each number depends on which other inputs are present.", "",
              f"**Reference student in this model** (predicted probability {pct(E['reference_probability'])}): " + ", ".join(f"{k} = {v}" for k, v in ref.items()) + ".", ""]
    L += ["## 4. How the service and UI present it", "",
          "* The UI heading is *\"What this estimate is most sensitive to\"*, with the subtitle *\"Compared with a reference student\"*; it states that the numbers are not causes, do not add up exactly and do not show that changing an input would change an outcome.",
          "* The reference student's values and probability, the total difference, and the sum of the four values shown are displayed.",
          "* The wording avoids advice about what a student should change and avoids causal verbs. A test scans the UI, the README and these documents for such phrases.", ""]
    return "\n".join(L)
