# How the "what it is sensitive to" numbers work (and what they are not)

> **Synthetic-looking demo data of unverified origin. These are properties of one file and of this model on it; they are not evidence about the fairness of any real selection process.**

The API field `top_factors` and the panel next to the probability show, for the four inputs the estimate is most sensitive to, a number of percentage points. This page says exactly what that number is, how it differs from causal attribution and from Shapley values, and measures how far it can be trusted. Numbers come from `python backend/training/fairness_audit.py`.

## 1. What the number is: local feature sensitivity against a reference student

For each input the service builds two comparisons and averages them:

1. **backward**: the student's own probability minus the probability when *only that input* is replaced by the reference value;
2. **forward**: the probability when *only that input* is moved from the reference value to the student's value, minus the reference student's probability.

`impact_points` is the average of the two, in percentage points. It answers: *how much does this fitted model's output respond when this single input is swapped between this student and a fixed reference student?*

**The reference student** is one synthetic profile, not an average of real students: the median of each numeric input in the training rows, the most common branch and the most common extracurricular answer. Its predicted probability is shown in the API response and in the UI.

## 2. What it is not

| | Local sensitivity (served) | Exact Shapley value (review only) | Causal effect |
|---|---|---|---|
| Question answered | How does the model's output change if one input is swapped with the reference value? | How is the gap between this student and the reference student shared out across inputs, averaging over every order in which inputs could be switched? | What would happen to the outcome if the input were changed in the world? |
| Uses only the model | Yes | Yes | **No**: needs a causal model or experiments |
| Contributions add up to the total difference from the reference | **No** | Yes, by construction | not applicable |
| Evaluates | 2 coalitions per input (all-others-present and none-present) | all coalitions (512 for nine inputs) | not applicable |
| Safe to read as advice about changing a feature | **No** | **No** | only with a valid causal design |

So the served numbers are an approximation to a Shapley-style attribution against one reference student, **not** Shapley values and **not** causal. A high value for study hours means the model reacts strongly to that field, not that studying more would change a student's real placement outcome. The model learned associations in a synthetic file; correlated inputs (below) share credit, and it says nothing about interventions.

## 3. Measured on 300 test students: Full model (with exam score)

**Non-additivity.** If the numbers were additive, the nine per-input values would sum to the total difference between the student and the reference student. They do not:

| | Mean | Median | 95th percentile | Maximum |
|---|---|---|---|---|
| Gap between the sum of all nine values and the total difference (points) | 3.2 | 1.8 | 10.6 | 20.5 |
| Gap between the sum of the four values shown and the total difference (points) | 3.4 | 1.6 | 13.6 | 21.6 |

This is why the API returns `total_change_points` and `sum_of_shown_points` next to the factors, and why the UI shows both and says they need not match.

**Agreement with exact Shapley values** (same reference student; exact values sum to the total difference to within 5.7e-14 points):

* mean absolute difference per input 0.38 points (median 0.01, 95th percentile 2.17, maximum 6.03);
* the single most influential input is the same for 98.0% of students and the top-four sets overlap by 99.9% on average;
* the sign agrees for 100.0% of inputs with an exact value of at least one point; mean rank correlation of the magnitudes 1.00.

On this model the served numbers track exact Shapley values closely for ranking and sign, and differ mainly in being non-additive. Moving the service to exact values would be feasible (nine inputs need 512 predictions per request) and would make contributions add up; it was **not** done in this phase because it changes the served numbers and would still not be causal.

**Correlated inputs.** One-at-a-time swaps can create profiles that rarely occur (for example a high exam score with a low previous score). The most correlated numeric pairs in the training rows: previous_score and exam_score (0.80); assignments_completed and exam_score (0.79); attendance and exam_score (0.75). Correlated inputs share credit, so each number depends on which other inputs are present.

**Reference student in this model** (predicted probability 42.5%): study_hours = 3.4, attendance = 75.6, sleep_hours = 6.8, internet_usage = 4.5, assignments_completed = 13.0, previous_score = 61.9, exam_score = 60.3, extracurricular = 0, branch = CSE.

## 3. Measured on 300 test students: Early-warning model (no exam score)

**Non-additivity.** If the numbers were additive, the nine per-input values would sum to the total difference between the student and the reference student. They do not:

| | Mean | Median | 95th percentile | Maximum |
|---|---|---|---|---|
| Gap between the sum of all nine values and the total difference (points) | 2.9 | 1.5 | 11.1 | 22.8 |
| Gap between the sum of the four values shown and the total difference (points) | 3.2 | 2.1 | 9.8 | 21.3 |

This is why the API returns `total_change_points` and `sum_of_shown_points` next to the factors, and why the UI shows both and says they need not match.

**Agreement with exact Shapley values** (same reference student; exact values sum to the total difference to within 4.3e-14 points):

* mean absolute difference per input 0.41 points (median 0.09, 95th percentile 1.94, maximum 6.37);
* the single most influential input is the same for 98.3% of students and the top-four sets overlap by 99.8% on average;
* the sign agrees for 100.0% of inputs with an exact value of at least one point; mean rank correlation of the magnitudes 1.00.

On this model the served numbers track exact Shapley values closely for ranking and sign, and differ mainly in being non-additive. Moving the service to exact values would be feasible (nine inputs need 512 predictions per request) and would make contributions add up; it was **not** done in this phase because it changes the served numbers and would still not be causal.

**Correlated inputs.** One-at-a-time swaps can create profiles that rarely occur (for example a high exam score with a low previous score). The most correlated numeric pairs in the training rows: assignments_completed and previous_score (0.70); attendance and assignments_completed (0.69); study_hours and attendance (0.62). Correlated inputs share credit, so each number depends on which other inputs are present.

**Reference student in this model** (predicted probability 43.5%): study_hours = 3.4, attendance = 75.6, sleep_hours = 6.8, internet_usage = 4.5, assignments_completed = 13.0, previous_score = 61.9, extracurricular = 0, branch = CSE.

## 4. How the service and UI present it

* The UI heading is *"What this estimate is most sensitive to"*, with the subtitle *"Compared with a reference student"*; it states that the numbers are not causes, do not add up exactly and do not show that changing an input would change an outcome.
* The reference student's values and probability, the total difference, and the sum of the four values shown are displayed.
* The wording avoids advice about what a student should change and avoids causal verbs. A test scans the UI, the README and these documents for such phrases.
