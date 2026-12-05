# Generated model summary

Generated from the saved model reports and API examples. The dataset is synthetic with unverified provenance. Results do not establish real-world validity.

<!-- BEGIN:results -->
Every model family received the **same tuning budget** (8 configurations, scored with 5-fold cross-validation repeated 2 times on the **training rows only**) and the family with the lowest cross-validated log loss was selected. The untouched 20% test split (1,990 students) was scored once, afterwards. Intervals are 95% bootstrap intervals over test students: they describe sampling noise in this one split of a synthetic file, not variation across cohorts, retraining runs or real populations.

**Model families, full model** (test metrics at the default 0.50 threshold):

| Model family | Configurations tried | CV log loss (lower is better) | Test accuracy (95% CI) | Test ROC-AUC (95% CI) |
|---|---|---|---|---|
| **Logistic Regression** (selected) | 8 of 8 | 0.3654 | 83.4% (81.8% to 84.9%) | 0.924 (0.913 to 0.935) |
| Gradient Boosting | 8 of 54 | 0.3717 | 82.7% (81.1% to 84.3%) | 0.922 (0.911 to 0.932) |
| Random Forest | 8 of 40 | 0.3804 | 82.3% (80.6% to 83.9%) | 0.916 (0.904 to 0.927) |
| Decision Tree | 8 of 60 | 0.4133 | 82.4% (80.7% to 84.0%) | 0.906 (0.894 to 0.918) |

On cross-validation the selected family is better than every other family on log loss in both models (corrected paired p at most 0.001; folds overlap, so this is approximate). On the test split the accuracy intervals of the families overlap heavily, so differences of about a point in accuracy or AUC should not be read as one model being meaningfully better.

**Deployed models on the test split** (decision threshold 0.50, Placed = positive class):

| Metric | Full model | Early-warning model (no exam score) |
|---|---|---|
| Accuracy | 83.4% (81.8% to 84.9%) | 82.4% (80.7% to 84.0%) |
| Balanced accuracy | 83.4% (81.8% to 84.9%) | 82.4% (80.7% to 84.0%) |
| Precision | 82.7% (80.4% to 85.1%) | 81.6% (79.2% to 84.0%) |
| Recall (true-positive rate) | 83.3% (81.0% to 85.6%) | 82.6% (80.2% to 84.9%) |
| Specificity | 83.4% (81.2% to 85.7%) | 82.2% (79.9% to 84.6%) |
| F1 | 0.830 (0.812 to 0.848) | 0.821 (0.801 to 0.839) |
| ROC-AUC | 0.924 (0.913 to 0.935) | 0.914 (0.902 to 0.925) |
| Average precision (PR-AUC) | 0.923 (0.910 to 0.935) | 0.912 (0.898 to 0.925) |
| Brier score (lower is better) | 0.112 (0.104 to 0.120) | 0.120 (0.112 to 0.128) |
| Log loss (lower is better) | 0.347 (0.326 to 0.369) | 0.368 (0.347 to 0.390) |
| Confusion matrix (TN / FP / FN / TP) | 850 / 169 / 162 / 809 | 838 / 181 / 169 / 802 |

The early-warning model is about 1.0 points less accurate on this split. That only shows it can run without an exam score on this synthetic file. It is **not** evidence that students can be flagged before exams, because the dataset does not say when the other inputs are recorded.
<!-- END:results -->

<!-- BEGIN:calibration -->
| | Full model | Early-warning model |
|---|---|---|
| Calibration method adopted | none | none |
| ECE, 10 equal-frequency bins (noise-only level) | 0.017 (0.018) | 0.013 (0.018) |
| Brier score vs always predicting the placed rate | 0.112 vs 0.250 | 0.120 vs 0.250 |

Sigmoid and isotonic calibration were tested with cross-fitting on the training rows; neither met the pre-specified rule (a corrected-significant log-loss gain and a lower ECE), so **no calibrator is used**. Calibration looks good on this synthetic file (reliability diagram: `docs/reports/assets/calibration.png`), which says nothing about real students.

**Decision threshold:** 0.50 (full) and 0.50 (early). It is chosen on training out-of-fold predictions only, by balanced accuracy (a cost-neutral criterion), and 0.50 is kept unless another value beats it by more than one standard error. Here the best grid value (0.48) improved balanced accuracy by 0.09 points against a standard error of 0.10, so 0.50 stayed. No costs of false positives or false negatives were specified, so no threshold is claimed optimal; the trade-offs across thresholds are in [`docs/reports/THRESHOLD_ANALYSIS.md`](THRESHOLD_ANALYSIS.md). It is stored in the model metadata and can be overridden with `PLACEMENT_THRESHOLD`.
<!-- END:calibration -->

<!-- BEGIN:fairness -->
* **Gender is never a model input**; it is used only to slice results offline. On the held-out test split the gender gap in true-positive rate is +3.0 points (-1.7 to +7.6); on the 7,960 out-of-fold training rows it is -0.3 (-2.7 to +2.1). The intervals include zero, so the data cannot distinguish a gap from sampling noise. That is not evidence of fairness either.
* **Branch is a model input and a potential proxy for unequal opportunity.** On the out-of-fold rows the true-positive rate ranges from 77.6% (MECHANICAL) to 86.1% (CSE), and placed rates differ by branch (41.7% to 55.4%). Removing branch would cost +0.0118 held-out log loss and would shift errors between groups rather than remove them; 13.9% of test students would receive a different label under some other branch. It was kept and documented, not silently removed or constrained.
* Rates carry Wilson intervals; groups with fewer than 30 (or 100) students, placed students or not-placed students are flagged and not interpreted (for example UNKNOWN branch: 27 test students). No intersectional analysis is possible with groups this small.
* Everything above describes a synthetic file; none of it is evidence about the fairness of any real selection process. Details: [`docs/reports/FAIRNESS_AUDIT.md`](FAIRNESS_AUDIT.md), [`docs/reports/BRANCH_REVIEW.md`](BRANCH_REVIEW.md).
<!-- END:fairness -->

<!-- BEGIN:explanations -->
The reference student is a single synthetic profile (median numeric inputs, the most common branch and extracurricular answer) whose predicted probability is 42.5% in the full model. Across 300 test students the nine per-input values differ from the total difference to the reference by 3.2 points on average (95th percentile 10.6, maximum 20.5), so they are **not additive**. Compared with exact Shapley values against the same reference, the mean absolute difference per input is 0.38 points, the most influential input matches for 98% of students, and the signs agree for 100% of inputs worth at least one point. Method and caveats: [`docs/reports/EXPLANATION_METHOD.md`](EXPLANATION_METHOD.md).
<!-- END:explanations -->

<!-- BEGIN:api -->
**Health and readiness** (`/live` is liveness only; `/ready` and `/health` return `503` when the models are not loaded and validated):

```bash
curl -s http://127.0.0.1:8000/ready
```

```json
{
  "status": "ok",
  "model_loaded": true,
  "artifact_schema_version": 1,
  "feature_count": 9,
  "models": {
    "full": "Logistic Regression",
    "early": "Logistic Regression"
  },
  "compatibility_warnings": []
}
```

**Prediction** (omit `exam_score` to use the early-warning model; `student_id` and `gender` are accepted but ignored):

```bash
curl -s -X POST http://127.0.0.1:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{"branch": "CSE", "study_hours": 5.5, "attendance": 85, "sleep_hours": 7, "internet_usage": 3, "assignments_completed": 8, "previous_score": 78, "extracurricular": "Yes", "exam_score": 82}'
```

<details><summary>Response (full model; real output of this repository's code)</summary>

```json
{
  "placement_status": "Placed",
  "placement_probability": 0.9716,
  "decision_threshold": 0.5,
  "model_variant": "full",
  "model_name": "Logistic Regression",
  "top_factors": [
    {
      "feature": "exam_score",
      "label": "Exam score",
      "display": "82%",
      "impact_points": 30.3
    },
    {
      "feature": "extracurricular",
      "label": "Extracurricular activities",
      "display": "Yes",
      "impact_points": 24.6
    },
    {
      "feature": "previous_score",
      "label": "Previous score",
      "display": "78%",
      "impact_points": 13.9
    },
    {
      "feature": "assignments_completed",
      "label": "Assignments completed",
      "display": "8 of 20",
      "impact_points": -11.4
    }
  ],
  "explanation": {
    "method": "local feature sensitivity against a reference student (two-point approximation; not causal, not Shapley, not additive)",
    "reference_student": [
      {
        "feature": "study_hours",
        "label": "Study time",
        "display": "3.4 h/day"
      },
      {
        "feature": "attendance",
        "label": "Attendance",
        "display": "75.6%"
      },
      {
        "feature": "sleep_hours",
        "label": "Sleep",
        "display": "6.8 h/day"
      },
      {
        "feature": "internet_usage",
        "label": "Internet use",
        "display": "4.5 h/day"
      },
      {
        "feature": "assignments_completed",
        "label": "Assignments completed",
        "display": "13 of 20"
      },
      {
        "feature": "previous_score",
        "label": "Previous score",
        "display": "61.9%"
      },
      {
        "feature": "exam_score",
        "label": "Exam score",
        "display": "60.3%"
      },
      {
        "feature": "extracurricular",
        "label": "Extracurricular activities",
        "display": "No"
      },
      {
        "feature": "branch",
        "label": "Branch",
        "display": "CSE"
      }
    ],
    "reference_probability": 0.4248,
    "total_change_points": 54.7,
    "sum_of_shown_points": 57.4,
    "note": "These numbers describe how this model's output responds to one input at a time, relative to a reference student. They are not causes, do not add up exactly, and do not show that changing an input would change a real student's outcome."
  },
  "warnings": [],
  "data_notice": "Demo project on a dataset that appears to be synthetic. Its origin, licence and label definition are unverified, so results do not describe real students or real placement outcomes."
}
```

</details>

**Notices for valid but unusual input** (excerpt of the response for an unrecognised branch, 36 hours of daily activity and an unusual combination; notices are informational and are not a reliability score):

```json
{
  "warnings": [
    {
      "code": "unknown_branch",
      "severity": "notice",
      "message": "The branch was not recognised, so it was treated as unknown. Very few students in the synthetic training data have an unknown branch, so this estimate rests on little information."
    },
    {
      "code": "daily_hours_over_24",
      "severity": "notice",
      "message": "Study, sleep and internet hours add up to more than 24 hours a day. These can overlap, so this is not necessarily an error, but it is unusual: no student in the synthetic training data exceeded 23 hours."
    },
    {
      "code": "unusual_combination",
      "severity": "notice",
      "message": "This combination of values is unusual compared with the synthetic training data, so the estimate may be less meaningful. This is a simple heuristic, not a validated detector, and the probability is not a measure of reliability."
    }
  ]
}
```

**Invalid input** (`422`; the submitted values are never echoed back):

```json
{
  "detail": [
    {
      "loc": [
        "body",
        "study_hours"
      ],
      "msg": "Input should be less than or equal to 12",
      "type": "less_than_equal"
    }
  ],
  "error": {
    "code": "invalid_input",
    "message": "One or more inputs are missing or outside the accepted range.",
    "fields": [
      "study_hours"
    ]
  }
}
```

**Models unavailable** (`503`; what the service answers if the artifacts are missing or incompatible):

```json
{
  "status": "unavailable",
  "model_loaded": false,
  "error": {
    "code": "artifacts_missing",
    "message": "Required model artifacts were not found: metadata.json, placement_full.joblib, placement_early.joblib. Looked in the models directory (PLACEMENT_MODELS_DIR or backend/artifacts).",
    "action": "Regenerate the artifacts in the pinned environment with `python backend/training/train_model.py` (see docs/reports/OPERATIONS.md), or restore a matching set of artifact files."
  }
}
```
<!-- END:api -->
