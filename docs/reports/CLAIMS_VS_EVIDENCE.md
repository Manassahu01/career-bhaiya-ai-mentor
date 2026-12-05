# Claims versus evidence

What this project says about itself, what supports each statement, and what has **not** been verified. "Verified" always means
verified *on the synthetic demo data and in the environment named*, never on real students.

Status key: **Verified (code/test)**: reproduced by code or an automated test in this repository; **Verified (run)**: checked by a command
run while preparing the release; **Stated limitation**: the project says it cannot establish this; **Not verified**: could not be checked here.

## Scientific claims

| Claim (where) | Evidence | Status |
|---|---|---|
| The data appears synthetic and its origin, licence and label definition are unverified (README, UI banner, dataset card, API) | `docs/DATASET_CARD.md` lists the observations; the model metadata records `source_verified: false`; frontend and API tests check the disclosure appears | Verified (code/test); provenance itself is an open question |
| Test metrics with 95% intervals (generated model summary) | Generated from `models/evaluation_report.json` by `train_model.py`; `scripts/update_readme.py --check` and a test fail if the generated summary differs; every metric was recomputed independently with scikit-learn (agreement to 1e-16) | Verified (code/test) for one random split of the synthetic file |
| The intervals describe sampling noise on this split only | `docs/MODEL_EVALUATION.md` section on what the intervals mean | Stated limitation |
| One model family is selected by cross-validated log loss and small differences are not over-read | Equal tuning budget test; corrected paired comparisons in the report; README wording | Verified (code/test) |
| Model selection, calibration and threshold choice never used the test set | A test scrambles the test labels and asserts every training-only decision is identical; the same check was run on the full standard protocol for both models | Verified (code/test) and (run) |
| No calibration method is adopted; calibration looks good on the synthetic file | Pre-specified rule and cross-fitted comparison in the report; reliability chart | Verified (code/test); says nothing about real students (stated) |
| The decision threshold is a cost-neutral 0.50, not an optimum | `docs/THRESHOLD_ANALYSIS.md`; the stored rule and its inputs are in the metadata | Verified (code/test); costs are unspecified (stated) |
| The early-warning model is **not** validated for use before exams | `docs/FEATURE_TIMING.md` (input timing unknown); README, UI tag and API text | Stated limitation |
| Study hours, attendance, sleep and internet use add no signal to the full model but do to the early model | Training-only cross-validated ablation with corrected paired tests (`docs/MODEL_EVALUATION.md` section 6) | Verified (code/test) on the synthetic file only |
| Gender is never a model input | Tests check feature lists, fitted models, metadata, that a gender column cannot change a prediction, and that the serving code does not import the audit | Verified (code/test) |
| No evidence of unfairness or fairness is claimed; gender gaps are within sampling noise; branch may encode unequal opportunity | `docs/FAIRNESS_AUDIT.md`, `docs/BRANCH_REVIEW.md`; 180 subgroup rates and intervals recomputed independently with scikit-learn and scipy | Verified (code/test) computations; no fairness conclusion is drawn (stated) |
| The "sensitivity" numbers are not causal, not exact Shapley values and not additive | `docs/EXPLANATION_METHOD.md` with measured gaps; tests compare the formula with a hand computation and with exact Shapley values on toy models; UI and API text | Verified (code/test) |
| Input notices are heuristics, not a validated detector or a confidence score | Training flag rate stored in metadata; tests check no confidence or reliability field exists and the message wording | Verified (code/test) |
| No real-world validation of any kind | Whole project | Stated limitation |

## Engineering claims

| Claim | Evidence | Status |
|---|---|---|
| The API never trains or writes at start-up and refuses unusable artifacts with a clear code | Tests: no training import, source scan, unchanged artifact directory, strict-mode exit, every failure code; run from a **read-only copy as an unprivileged user with two workers** | Verified (code/test) and (run) |
| `/health` and `/ready` return 503 when the models are not usable; `/live` stays 200 | Tests and a real server started with missing artifacts | Verified (code/test) and (run) |
| Pinned dependencies reproduce the same results | `pip freeze` of a fresh environment installed from `requirements-dev.txt` + `constraints.txt` equals `constraints.txt` (40 packages); re-training there reproduced the evaluation and fairness reports exactly with byte-identical model files | Verified (run), for Linux x86_64, Python 3.12.3 only |
| The pinned libraries support Python 3.11 and newer | Declared in `pyproject.toml` and checked against the libraries' own `Requires-Python`; syntax checked for 3.11 by the linter | **Not verified** by running on Python 3.11 |
| The test suite and lint pass | Final counts are in the delivery report; reproduced from the unzipped deliverable | Verified (run) |
| The frontend renders notices, handles 422 / 503 / network / malformed responses and never parses response text as HTML | 12 jsdom tests replaying real API responses, plus five deliberate breakages each caught | Verified (code/test) in jsdom; **not verified** in real browsers or with assistive technology |
| The notebook executes and matches the saved results | Executed top to bottom in a clean environment built from `requirements-notebook.txt` with no errors | Verified (run); the Jupyter packages themselves are not fully locked |
| The Docker image builds, runs as non-root, validates artifacts and passes its health check | Dockerfile, `.dockerignore`, `render.yaml` and CI checked by static tests; the same behaviour reproduced without Docker (read-only tree, uid 65534, the exact `HEALTHCHECK` command) | **Not verified**: Docker was not available; the CI `docker` job will build it |
| GitHub Actions workflows pass | YAML structure tested | **Not verified**: they have not run on GitHub |

## Links and deployment

| Claim | Evidence | Status |
|---|---|---|
| `https://github.com/Manassahu01/Student_placement_Prediction_app` exists and is public | Fetched while preparing the release (HTTP 200) | Verified (run) at that time; it contained the **earlier** project |
| The Render application `https://student-placement-prediction-app.onrender.com/` is the intended application URL | Supplied by the project owner | Stated; **Not verified**: the site could not be reached from the preparation environment, so neither "running" nor "which version" is known |
| This release is deployed | None | **Not verified**: nothing was pushed or deployed; see `docs/DEPLOYMENT_CHECKLIST.md` |
| Accessible and responsive interface | Labels for all inputs, ARIA live regions for notices and errors, responsive CSS reviewed and static checks in the tests | Partly verified; no automated accessibility audit or screen-reader testing |

## What this document does not say

It does not say the models are accurate for real students, fair, well calibrated outside this file, safe for any decision, or that the
deployment is healthy. It says what was measured, where, and with what limits.
