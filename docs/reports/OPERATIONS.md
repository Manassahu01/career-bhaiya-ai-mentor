# Operations guide: environment, artifacts, health checks, deployment

> Everything the service predicts comes from models trained on a **synthetic demo dataset of unverified origin**. Nothing in this
> guide, and no health check, validates real-world performance. "Ready" means the files are present and consistent, not that
> a prediction is reliable.

## 1. Supported environment and what has been verified

| Item | Value |
|---|---|
| Python | **3.12** is the only version verified. `>=3.11` is the minimum the pinned scikit-learn 1.8, NumPy 2.4 and pandas 3.0 declare (checked by a test); 3.11 itself has not been run. |
| Pinned libraries | `requirements.txt` (serving), `requirements-train.txt` (+ matplotlib), `requirements-dev.txt` (+ pytest, httpx, PyYAML, ruff). `constraints.txt` is the full `pip freeze` of the tested environment (40 packages). |
| Installed from the committed files only | `pip install -r requirements-dev.txt -c constraints.txt` into a fresh virtual environment gave a `pip freeze` identical to `constraints.txt`. |
| Re-run in that environment | The full test suite, `python train_model.py` (standard profile) and the artifact check. See the verification record at the end of this guide. |
| Not locked | The notebook environment (`requirements-notebook.txt` pins only direct dependencies). |
| Not verified here | Python 3.11, other operating systems, and a Docker build (Docker was not available in the environment used; the Dockerfile is checked statically and by simulation, see section 8). |

A lock file records versions; it does not by itself guarantee identical results. What was actually checked is stated above.

## 2. Install

```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements-dev.txt -c backend/constraints.txt
PYTHONPATH=backend python -m app.ml.artifacts           # validates the committed model artifacts
python -m uvicorn app.main:app --app-dir backend --reload
```

Serving only: `pip install -r backend/requirements.txt -c backend/constraints.txt`.

## 3. Model artifacts

The service **reads** these files and never creates, retrains or modifies them:

| File | Purpose |
|---|---|
| `backend/artifacts/placement_full.joblib`, `backend/artifacts/placement_early.joblib` | The two fitted models (pickles). |
| `backend/artifacts/metadata.json` | Artifact schema version, library versions and training configuration used to build them, SHA-256 and size of each model file, thresholds, metrics, reference student, input-combination reference, data disclosure. |

At start-up the service checks, in order: files present, metadata parses, schema version supported, required fields present,
runtime compatible, model files match their checksums, models load and expose exactly the listed input columns (never gender),
a stored reference student scores to a valid probability, and the threshold configuration is valid. The first failure is
reported with a stable code and an action.

> `.joblib` files are pickles. The checksum detects corruption and mismatched runs; it is **not** a defence against someone who
> can write both a file and the metadata. Only serve artifacts you built.

### Compatibility rules

* **scikit-learn must match exactly** (pickled scikit-learn models are not portable across versions).
* **numpy** must match in major version. Differences in numpy minor, pandas, scipy, joblib or Python minor version load with a
  warning (shown in `/ready` as `compatibility_warnings`); predictions are not re-verified in that case.

### Regenerating artifacts (deliberately, never at start-up)

Do this after an intentional environment change, a data change or a code change that alters the models:

```bash
python -m pip install -r backend/requirements-dev.txt -c backend/constraints.txt     # the pinned environment
python backend/training/train_model.py                  # standard profile, about 5-8 minutes on one core
PYTHONPATH=backend python -m app.ml.artifacts          # validate what was written
python scripts/update_readme.py        # refresh the README's generated numbers and API examples from the new reports
python -m pytest -q                    # tests compare documents, reports, README and metadata with each other
```

`backend/training/train_model.py` is the only code that writes artifacts. It writes each file to a temporary name and renames it, writes
`metadata.json` **last** (its checksums mark the files as one consistent set), and takes a lock so two training runs cannot
interleave. A standard run into the default `backend/artifacts/` directory also regenerates the charts, `docs/reports/MODEL_EVALUATION.md`,
`docs/reports/THRESHOLD_ANALYSIS.md`, the fairness report and its documents. Other options:

* `python backend/training/train_model.py --models-dir /some/dir`: write the artifacts elsewhere; nothing tracked is touched, charts and documents are not regenerated.
* `python backend/training/train_model.py --profile quick`: about 1 minute, smaller search budget, for experiments only.
* The manual GitHub workflow `retrain.yml` trains into a scratch directory and uploads the artifacts for review.

After an environment change that you want to adopt, update the pins, install, re-run the tests, retrain, and commit
`requirements*.txt`, `constraints.txt`, the artifacts and the regenerated documents together. Do not upgrade packages without doing this.

There is deliberately **no** start-up retraining fallback, not even a disabled one. If you want a development-time shortcut,
run `python train_model.py --profile quick` yourself.

## 4. Endpoints

| Endpoint | Meaning | Status codes |
|---|---|---|
| `GET /live` | The process is up. | always 200 while the process runs |
| `GET /ready` | Validated model artifacts are loaded. | 200, or **503** with `error.code` and `error.action` |
| `GET /health` | Kept for compatibility with earlier monitors; identical to `/ready`. | 200 or **503** |
| `GET /model-info` | Metrics, thresholds, artifact schema, runtime and training command. | 200 or 503 |
| `POST /predict` | Probability, decision, what the estimate is sensitive to, and input notices. | 200, 422, 503, 500 |

Health responses contain model names, schema version and diagnostics only: no student data. Logs record the failure code and
the request path, never request bodies, student ids or input values.

## 5. Error codes

Start-up / readiness (`error.code` in 503 responses and in the `python -m placement.artifacts` output):

| Code | Meaning | What to do |
|---|---|---|
| `artifacts_missing` | The models directory or a required file is missing. | Regenerate (section 3) or restore the files; check `PLACEMENT_MODELS_DIR`. |
| `metadata_invalid` | `metadata.json` is unreadable, not an object, or lacks required fields or checksums. | Regenerate. |
| `artifact_schema_unsupported` | The artifacts come from a different (older or newer) version of the project. | Regenerate with this version of the code. |
| `runtime_incompatible` | scikit-learn (exact) or numpy (major) differs from the build environment. | Install the pinned environment, or regenerate in the environment you are using. |
| `artifact_corrupt` | A model file's checksum does not match the metadata (truncated, partly written, or from another run). | Restore the files or regenerate. |
| `artifact_unreadable` | A model file could not be unpickled. | Regenerate. |
| `artifact_feature_mismatch` | A model's input columns differ from the metadata, or gender appears as an input. | Regenerate; investigate how the files diverged. |
| `artifact_smoke_test_failed` | A model could not score the stored reference student or returned an invalid probability. | Regenerate. |
| `invalid_configuration` | A `PLACEMENT_THRESHOLD*` variable is not a number strictly between 0 and 1. | Fix or unset it. |

Request errors: `invalid_input` (422: out-of-range or malformed fields; the submitted values are not echoed), `not_found`,
`method_not_allowed`, `http_error`, `internal_error` (500: generic; details go to the log without payloads).

## 6. Configuration

| Variable | Default | Effect |
|---|---|---|
| `PLACEMENT_MODELS_DIR` | `./models` | Where the artifacts are read from. |
| `PLACEMENT_STRICT_STARTUP` | unset locally; `1` in the Docker image | If set, the process exits at start-up when the artifacts are unusable instead of serving 503s. |
| `PLACEMENT_THRESHOLD`, `PLACEMENT_THRESHOLD_FULL`, `PLACEMENT_THRESHOLD_EARLY` | stored value (0.50) | Override the decision threshold (a number strictly between 0 and 1). |
| `PORT` | 8000 | Port used by the Docker `CMD`. |
| `WEB_CONCURRENCY` | 1 | Number of uvicorn workers. Safe to raise: workers only read the artifacts. |

## 7. Input notices (not errors)

Values outside the accepted ranges are rejected with 422. Valid but unusual input is answered normally with `warnings`
(severity always `notice`):

* `unknown_branch`: the branch was not recognised and was treated as unknown.
* `daily_hours_over_24`: study + sleep + internet hours exceed 24 (activities can overlap, so not necessarily an error).
* `unusual_combination`: the numeric inputs are far from the training rows by a squared-Mahalanobis-distance rule (chi-square 99.9% cut-off; it flagged a small fraction of the training rows themselves: see `input_reference.training_flag_rate` in the metadata).

These are simple heuristics. They are **not** a validated out-of-distribution detector and not a confidence or reliability
score; a response without notices is not thereby trustworthy. No confidence score is produced.

## 8. Docker and deployment

```bash
docker build -t placement .
docker run --rm -p 8000:8000 placement          # add --read-only to prove nothing is written
python scripts/smoke_test.py http://127.0.0.1:8000
```

The image installs the pinned dependencies, copies only the serving code, templates and the three artifact files (an
allow-list in `.dockerignore`: no dataset, notebook, tests or documents), **validates the artifacts at build time** and does not
train. It runs as an unprivileged user (uid 10001) with `/app` read-only, sets `PLACEMENT_STRICT_STARTUP=1`, and has a
`HEALTHCHECK` on `/health`, which returns 503 whenever the models are not loaded and validated.

`render.yaml` points a Render web service at this Dockerfile with `healthCheckPath: /health`. No deployment has been performed
from this repository and no live URL is claimed.

## 9. CI

`ci.yml`: **lint** (ruff), **test** (artifact validation + the full test suite, no retraining), **frontend** (the real page in jsdom against recorded API
responses: `npm ci --prefix tests/frontend && npm test --prefix tests/frontend`), **docker** (build, non-root check, smoke test from a
`--read-only` container, refusal to start without artifacts). `retrain.yml` is manual only. None of these workflows has run on GitHub yet.

Updating the public repository and redeploying: `docs/DEPLOYMENT_CHECKLIST.md`. What is and is not verified: `docs/CLAIMS_VS_EVIDENCE.md`.

## 10. Verification record (final release)

Run on Linux x86_64, Python 3.12.3, in a virtual environment created from `requirements-dev.txt -c constraints.txt` only.

| Check | Result |
|---|---|
| `pip freeze` of that environment vs `constraints.txt` | identical (40 packages) |
| `python train_model.py` (standard) in that environment | about 7.5 minutes; evaluation and fairness reports identical to the previous phase, both model files byte-identical |
| `python -m placement.artifacts` | schema v1, both models valid |
| `python -m pytest -q` | 235 passed, 1 skipped (the Docker build test: no Docker available) |
| `ruff check .` (Python 3.11 syntax target) | clean |
| `npm ci --prefix tests/frontend && npm test --prefix tests/frontend` | 12 of 12 passed (the real page in jsdom, replaying recorded API responses) |
| `python scripts/update_readme.py --check` | README numbers and API examples are current |
| Notebook executed top to bottom in a separate environment installed from `requirements-notebook.txt -c constraints.txt` | no errors, all code cells executed |
| Service from a **read-only copy as an unprivileged user (uid 65534)**, strict start-up, 2 workers | smoke test passed; the Dockerfile's `HEALTHCHECK` command exited 0; `/`, `/docs`, `/live`, `/ready`, `/health`, `/model-info` all 200; nothing written; no student id or input value in the server log |
| Artifacts missing, strict start-up | process exits with status 1 and the `artifacts_missing` diagnostic |
| Artifacts missing, non-strict | `/live` 200; `/ready`, `/health`, `/model-info`, `/predict` 503; the `HEALTHCHECK` command exits 1; the smoke test fails |

**Not verified in this environment:** an actual `docker build` / `docker run` (Docker was not available; the CI `docker` job performs it),
the GitHub Actions workflows (they have not run on GitHub), Python 3.11, other operating systems, real browsers and assistive
technology (the page is tested in jsdom), the Render application (it could not be reached from the preparation environment), and any
deployment. See `docs/CLAIMS_VS_EVIDENCE.md` and `docs/DEPLOYMENT_CHECKLIST.md`.
