# Data-cleaning policy

Implemented in `placement/data.py` (`clean_dataset`). The same function is used by training, the notebook, the tests
and the data audit, so a record is cleaned in exactly one way. Counts below are produced by that function
(`load_dataset_with_report`), are stored in `models/metadata.json` under `data.cleaning`, and are checked by tests.

## Policy in one paragraph

Exact duplicate rows are removed. Category spellings are normalised. A numeric value outside its documented
plausible range is **set to missing** (not clipped, not the whole row dropped) and is later imputed inside the
scikit-learn pipeline using training-set medians. Values on or inside the range limits are kept, however extreme.
No record is dropped for having a bad value and no label is changed. At prediction time the API **rejects**
out-of-range values (HTTP 422) using the same limits.

## What each rule changed (9,950 unique rows kept)

| Rule | Records affected | Values affected |
|---|---|---|
| Exact duplicate rows (same `student_id` and identical values) removed | 50 of 10,000 rows | n/a |
| Same values under different `student_id` | 0 (would be kept: different students) | n/a |
| Gender normalised (6 spellings -> Female/Male) | all | n/a |
| Branch normalised (21 spellings -> 6 branches); missing -> `UNKNOWN` | 99 missing; 0 unrecognised | n/a |
| `study_hours` outside 0-12 -> missing | 8 | 8 (all above 12: 16.0 to 21.3) |
| `sleep_hours` outside 3-12 -> missing | 7 | 7 (4 below 3: 1.0, 1.0, 1.0, 1.5; 3 above 12: 14.0 x3) |
| `internet_usage` outside 0-12 -> missing | 6 | 6 (all above 12: 12.3, 19.0 to 21.5) |
| `attendance` outside 0-100, `assignments_completed` outside 0-20, `previous_score` / `exam_score` outside 0-100 | 0 | 0 |
| **Any numeric rule** | **21 records (0.2%)** | **21 values** |
| Rows dropped for a bad value / labels changed | 0 / 0 | n/a |

Values exactly on a limit are kept (for example 164 students with 0 study hours, 147 with 100% attendance).

## Why "missing" instead of clipping (what changed from before)

The previous code clipped out-of-range values to the nearest limit, so 21.3 study hours became 12.0. That
manufactured a plausible-looking value nobody reported and hid how many values were affected. Setting the value to
missing says "this measurement is not usable", reuses the pipeline's existing imputation, and makes the count
visible.

## Evidence that these values are errors, not plausible extremes

* They are separated from the rest of each distribution by wide gaps: study hours go 9.5 -> 16.0, sleep hours
  10.0 -> 14.0 and 3.0 -> 1.5, internet hours 10.6 -> 12.3 -> 19.0.
* Several repeat round numbers (sleep 1.0 three times, sleep 14.0 three times, study 20.0 twice).
* Before cleaning, 13 students had study + sleep + internet hours above 24 per day (maximum 36.3). After
  setting the 21 values to missing, **no** student exceeds 24 (maximum 23.0), so every impossible time budget was
  explained by these values. No time-budget rule is applied beyond that, because online and study time can overlap.

## Judgement calls and limits of this policy

* The ranges are **judgement-based**, not derived from the data, and the dataset has no data dictionary or units
  (see `DATASET_CARD.md`). They are the same limits the API enforces.
* `internet_usage = 12.3` (0.3 above the limit) is the one borderline case: it is isolated (the next lower value is
  10.6) but not physically impossible. It was treated like the others for consistency with the API limit. One value;
  it cannot change any conclusion.
* Plausible extremes are preserved. The policy does not treat statistical outliers inside the limits as errors.
* Imputation (training medians, `most_frequent` for binary inputs, `UNKNOWN` for branch) happens **inside** the
  pipeline, fitted on training data only. At inference the API requires every field except `exam_score`, so the
  imputation path is exercised in training, not by normal API requests.

## Effect on the models

The policy changes 21 of about 70,000 numeric values, and the models were retrained on the cleaned data without any
tuning change. Metric changes were small (logistic regression, full model: test accuracy 83.5% -> 83.6%, test
ROC-AUC 0.924 -> 0.924; early model: 82.5% -> 82.4%, 0.914 -> 0.914). The largest single change was the random
forest's test accuracy (82.7% -> 82.1%), which is within the noise of a 1,990-row test set. These differences are
reported for transparency; they are not a reason to prefer either cleaning rule.
These are Phase 1 numbers. Models were later re-tuned under the equal-budget protocol, so current results
are in [`MODEL_EVALUATION.md`](MODEL_EVALUATION.md).

## How this is tested

`tests/test_cleaning.py` covers out-of-range values for every numeric column on both sides of each limit, boundary
values, plausible extremes, missing values, non-numeric entries, duplicate handling, label preservation, rejection of
unsupported categories, the counts on the committed dataset, imputation using training statistics only, and that the
API limits equal the training limits.
