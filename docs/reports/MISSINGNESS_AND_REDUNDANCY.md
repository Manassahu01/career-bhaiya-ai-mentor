# Missingness and redundant-feature analysis

> **Update (Phase 2).** Section 2 below was produced in Phase 1 with fixed model settings. It was re-checked on the final, equal-budget
> pipeline using training rows only; the current numbers are in [`MODEL_EVALUATION.md`](MODEL_EVALUATION.md) section 6 and the conclusion is unchanged
> (the four inputs add no usable signal in the full model but do in the early-warning model; no field is removed). The nonlinear
> (gradient boosting) check below is from Phase 1 and was not repeated.

All numbers here come from `python data_audit.py` (results in `data_audit_results.json`). **Only the training
rows (7,960 of 9,950) were analysed**; the held-out test rows were never used for any decision. Cross-validation
is 5-fold repeated 3 times on those training rows. Differences between models use a corrected resampled t-test
(Nadeau-Bengio), which is approximate. A result of "no detectable effect" is **not** proof that there is no effect.

## 1. Are missing-value indicators justified? **No.**

Rule fixed before the analysis was run: add indicator columns only if (a) missingness is associated with the label
(Holm-adjusted p < 0.05) **and** (b) cross-validation shows a log-loss improvement (corrected p < 0.05).

| Column | Missing in training rows | Placed when missing | Placed when observed | Holm-adjusted p |
|---|---|---|---|---|
| `study_hours` | 250 (3.1%) | 47.6% | 48.8% | 1.00 |
| `attendance` | 314 (3.9%) | 44.3% | 49.0% | 0.75 |
| `sleep_hours` | 243 (3.1%) | 46.5% | 48.9% | 1.00 |
| `internet_usage` | 235 (3.0%) | 51.9% | 48.7% | 1.00 |
| `assignments_completed` | 196 (2.5%) | 49.5% | 48.8% | 1.00 |
| `previous_score` | 273 (3.4%) | 47.3% | 48.9% | 1.00 |
| `branch` (UNKNOWN) | 72 (0.9%) | 50.0% | 48.8% | 1.00 |

* **(a) fails.** No column's missingness is associated with the label after correction (smallest raw p = 0.107, for
  attendance).
* Missingness cannot be predicted from the other inputs (cross-validated AUC 0.48–0.53, where 0.5 means no
  information), and values do not go missing together more than chance (largest pairwise correlation 0.017; rows
  with 0/1/2/3 missing: 6,510 / 1,322 / 123 / 5 observed against 6,504 / 1,335 / 116 / 5 expected if independent).
  This looks like missing-completely-at-random. Missing-not-at-random cannot be tested from the data itself.
* **(b) fails.** Adding indicators did not improve held-out log loss in any of four model/variant combinations:

| Variant | Model | Change in log loss with indicators (95% CI) | p |
|---|---|---|---|
| full | logistic regression | +0.0003 (-0.0006, +0.0013) | 0.47 |
| full | gradient boosting | +0.0001 (-0.0004, +0.0006) | 0.69 |
| early | logistic regression | +0.0003 (-0.0007, +0.0012) | 0.57 |
| early | gradient boosting | -0.0003 (-0.0007, +0.0000) | 0.075 |

**Decision:** keep median imputation inside the pipeline with no indicator columns. The model feature schema is
unchanged. `branch` already has its own `UNKNOWN` category. Revisit only with real data where missingness could be
informative (for example a field left blank because a student dropped out).

## 2. Do study hours, attendance, sleep and internet use add little? **Only in the full model.**

The earlier audit reported that these four inputs add no conditional signal. That finding holds for the **full**
model (with `exam_score`) but **not** for the **early-warning** model, which has no exam score. This analysis
corrects the earlier summary.

### Evidence, per input

Odds ratio (OR) per +1 standard deviation, holding the other inputs fixed (complete-case logistic regression on
6,563 training rows, 95% bootstrap interval). "Drop" is the change in cross-validated log loss when only that input
is removed (positive = worse), logistic regression.

| Input | Marginal correlation with label | Full model: OR (95% CI), LRT p | Early model: OR (95% CI), LRT p | Early model: drop effect |
|---|---|---|---|---|
| `study_hours` | +0.39 | 1.00 (0.89-1.11), p = 0.96 | 1.44 (1.30-1.59), p < 1e-14 | +0.0051 (p = 0.001) |
| `attendance` | +0.49 | 1.02 (0.91-1.15), p = 0.72 | 1.20 (1.08-1.35), p = 0.001 | +0.0008 (n.s.) |
| `sleep_hours` | +0.02 | 1.02 (0.95-1.10), p = 0.57 | 1.14 (1.06-1.22), p = 0.0003 | +0.0005 (n.s.) |
| `internet_usage` | -0.28 | 1.02 (0.93-1.11), p = 0.64 | 0.86 (0.79-0.92), p < 1e-4 | +0.0015 (n.s.) |

(Full-model drop effects, all four together: log loss changes by -0.0005 for logistic regression, p = 0.005, and
-0.0011 for gradient boosting, p = 0.019, i.e. a very slightly **better** score without them, with AUC changes
of +0.0003 and +0.0004. Early model, all four together: +0.0137 and +0.0100 worse, p < 0.001, AUC -0.007 and -0.006.)

### Why one test is not enough, and what else was checked

* Marginal correlations are large (attendance 0.49) while conditional effects in the full model are close to zero
  (confidence intervals within about 0.9-1.15 odds per standard deviation). The inputs share signal with the exam
  score (its variance inflation factor is 6.6, the highest; the others are 1.0-2.9), which carries that signal in the full
  model.
* A flexible model (gradient boosting) gives the same conclusion as the linear one, so this is not only a
  linearity artefact.
* The intervals above show the size of effect the data can rule out; they are narrow for the full model but they
  describe this one dataset only.
* Differences in cross-validated log loss when removing inputs are tiny in the full model (about 0.1-0.3%), far
  too small to justify changing the product on their own.

### Recommendation per input

| Input | Recommendation | Reason |
|---|---|---|
| `study_hours` | **Keep** in schema, API and UI | The strongest of the four in the early model; removing it measurably hurts that model |
| `attendance` | **Keep** | Small but significant conditional signal in the early model; strong marginal relationship |
| `sleep_hours` | **Keep**, flag as weakest | Smallest effect and not significant on its own in cross-validation; best candidate for review once real data exists |
| `internet_usage` | **Keep** | Consistent negative effect in the early model |

**Overall: do not remove any field, from the model, the API schema or the UI, in this phase.** Both model variants
share one input form, the early model needs all four, and removing inputs would change the public API for a gain
of about 0.001 log loss in the variant where they look redundant. Whether the full model should omit them is a
Phase 2 (model evaluation) question and should be decided with confidence intervals, not from this result alone.

## 3. What this analysis cannot tell us

* It describes one file that appears to be synthetic. Real data could behave differently, in either direction.
* "No detectable conditional effect" is not "no effect"; the bootstrap intervals show the range still possible.
* The 0.05 thresholds are conventions; the corrected t-test is approximate and the three CV repeats are not
  independent.
* Missing-not-at-random mechanisms cannot be detected from the file alone.
