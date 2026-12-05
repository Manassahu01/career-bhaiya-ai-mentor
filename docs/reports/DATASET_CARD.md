# Dataset card: `student_performance_dataset.csv`

> **Treat this as synthetic demo data.** The file shows many signs of being generated rather than collected
> (listed below), but the repository contains no statement of where it came from, so its origin is
> **unverified**. Nothing in this project describes real students or real placement outcomes.

This card separates what was **verified from the files**, what is **assumed**, and what is **unresolved**.
Numbers below come from `placement/data.py` and `data_audit.py` and can be regenerated; they are not copied
from any outside source.

## 1. Verified facts (checked in this repository)

| Item | Fact |
|---|---|
| File | `student_performance_dataset.csv`, 10,000 rows, 12 columns |
| Columns | `student_id`, `gender`, `branch`, `study_hours`, `attendance`, `sleep_hours`, `internet_usage`, `assignments_completed`, `previous_score`, `extracurricular`, `exam_score`, `placement_status` |
| Duplicates | 50 exact duplicate rows (same `student_id` and identical values); 9,950 unique rows remain |
| Target | `placement_status` is `Placed` (4,856) or `Not Placed` (5,094) after de-duplication: 48.8% placed |
| Identifiers | `student_id` looks like `STU01978`; unique after de-duplication; carries no signal (correlation with the label about 0.004) and is not a model input |
| Messy categories | 6 spellings of gender and 21 spellings of branch (case/spacing variants), 99 missing branch values |
| Missing values | About 2.5–4.0% missing per numeric column except `exam_score` (none missing), and 99 missing branch values; see the cleaning policy for the exact share of rows with at least one missing input |
| Out-of-range values | 21 numeric values in 21 records fall outside the plausible ranges (study 8, sleep 7, internet 6). See `DATA_CLEANING_POLICY.md` |
| Licence | The repository's `LICENSE` (MIT) is a software licence for the code; it does not mention the dataset |
| Provenance records | None in the repository: no source, collection method, date, consent statement, data dictionary or generation script |

## 2. Why it is treated as synthetic (observations, not proof)

These are reproducible observations that are *consistent with* generated data. None of them identifies a
generator, and a real but heavily cleaned dataset could show some of them.

* Exact duplicate rows that repeat the same `student_id`, plus case and spelling variants of categories, look like
  deliberately injected noise.
* Out-of-range values are far from the bulk of each distribution (for example study hours jump from 9.5 to 16.0)
  and repeat round numbers (sleep 1.0 three times and 14.0 three times; study 20.0 twice).
* Values pile up exactly on range limits: 164 students with 0 study hours, 147 with 100% attendance, 622 with all
  20 assignments.
* `extracurricular` and `gender` are statistically independent of every other input (absolute correlation at most
  0.02), unusual for real student records.
* Given the exam score, four inputs (study hours, attendance, sleep, internet use) show no detectable extra signal
  for the label (see `MISSINGNESS_AND_REDUNDANCY.md`); without the exam score they do. That pattern fits an exam
  score that sits between those inputs and the label.

## 3. Intended and non-intended use

* **Intended:** a portfolio and teaching demonstration of an end-to-end machine-learning workflow (cleaning,
  modelling, API, web page).
* **Hypothetical use the notebook discusses:** a placement office using a prediction to offer support to students
  who look less likely to be placed. This has **not** been validated and cannot be validated on this data.
* **Not intended:** decisions about real students (admission, support allocation, hiring, ranking) or any claim
  about real placement outcomes.

## 4. Target definition

`placement_status` is the label. The data does **not** say what counts as "Placed" (campus or off-campus, offer
or joining, employer type, pay), over what time window, or whether declined offers count. How the label was
produced could **not be verified from the repository**; no generation or labelling code exists here.

## 5. Features (meanings are inferred from column names)

There is no data dictionary. Units and definitions below are **assumptions** taken from names and from the
project's README, and are marked as such.

| Column | Type | Observed range | Assumed meaning (unverified) |
|---|---|---|---|
| `gender` | text | Female/Male after cleaning | Student gender. Kept only for the fairness audit, never a model input |
| `branch` | text | 6 branches + UNKNOWN | Degree branch: CIVIL, COMMERCE, CSE, ECE, IT, MECHANICAL |
| `study_hours` | number | 0–12 after cleaning | Typical hours of study per day (unit assumed) |
| `attendance` | number | 0–100 | Class attendance percentage (assumed) |
| `sleep_hours` | number | 3–12 after cleaning | Typical hours of sleep per day (unit assumed) |
| `internet_usage` | number | 0–12 after cleaning | Typical hours online per day (unit assumed) |
| `assignments_completed` | number | 0–20 | Count of assignments completed; out of 20 is assumed |
| `previous_score` | number | 20–100 | An earlier academic score; which assessment is unknown |
| `extracurricular` | Yes/No | | Takes part in extracurricular activities; when recorded is unknown |
| `exam_score` | number | 0–100 | An exam score; which exam and when is unknown |
| `placement_status` | Placed / Not Placed | | The label (see section 4) |

When each input would be known is documented in [`FEATURE_TIMING.md`](FEATURE_TIMING.md).

## 6. Known limitations

* **Origin, licence and consent unknown.** Redistribution rights for the CSV are not established.
* **Synthetic-looking data cannot support real-world claims.** High ROC-AUC on this file measures how well a model
  recovers the file's own structure, not performance on real students.
* **Label process unverified**, so target leakage cannot be ruled out or confirmed (timing is unknown).
* **No timestamps, cohorts or institutions**, so generalisation to a new batch, time period or college cannot be
  tested.
* **Self-reported habits** (sleep, study, internet) are measured with unknown accuracy.
* **Small subgroups**: some branch and gender subgroups in the test split have under 30 students, so subgroup
  results are uncertain (to be addressed in the fairness phase).

## 7. Unresolved questions (need the data owner or a verified real dataset)

1. Where did the file come from, who owns it, and under what licence may it be shared?
2. Is it real, anonymised real, or synthetic? If synthetic, how was the label generated?
3. What does "Placed" mean, and when was it recorded relative to each input?
4. What are the units and definitions of each column?
5. Do the same relationships hold for another cohort, year or college?

## 8. What was done to the data in this project

See [`DATA_CLEANING_POLICY.md`](DATA_CLEANING_POLICY.md): exact duplicates removed; categories normalised;
implausible numeric values set to missing instead of clipped; no records dropped for bad values; no labels changed.
