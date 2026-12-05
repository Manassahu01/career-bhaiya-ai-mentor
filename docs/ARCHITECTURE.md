# Career Bhaiya — System Architecture

> **Synthetic data disclosure:** The placement prediction models are trained on a synthetic student performance dataset of unverified origin. Results describe how the fitted statistical models respond to their inputs and do not predict real-world student placement outcomes.

## 1. High-Level Separation of Concerns

Career Bhaiya is structured into two independent top-level applications plus offline ML lifecycle tooling:

```text
+-----------------------------------+       HTTP / JSON       +--------------------------------------+
|  Frontend (React 18 + TS + Vite)  | ----------------------> |   Backend (FastAPI, Read-Only)       |
|  frontend/src/                    |                         |   backend/app/                       |
|  - Explore & Onboarding           |  GET  /health, /ready   |   - api/routes/ (thin HTTP handlers) |
|  - AI Student Mentor (/api/chat)  |  GET  /model-info       |   - schemas/    (Pydantic validation)|
|  - Placement Simulator (/predict) |  POST /predict          |   - services/   (business logic)     |
|                                   |  POST /api/chat         |   - ml/         (inference & checks) |
+-----------------------------------+                         |   - core/       (config, errors, log)|
                                                              +-------------------+------------------+
                                                                                  | reads (SHA-256 verified)
                                                                                  v
+-----------------------------------+     writes offline      +--------------------------------------+
|  Offline ML Pipeline              | ----------------------> |   Saved Model Artifacts              |
|  backend/training/                |                         |   backend/artifacts/                 |
|  - train_model.py                 |  reads data/            |   - placement_full.joblib            |
|  - data_audit.py                  |  writes docs/reports/   |   - placement_early.joblib           |
|  - fairness_audit.py              |                         |   - metadata.json                    |
+-----------------------------------+                         +--------------------------------------+
```

## 2. Request Flows

### 2.1 Production SPA Serving (`GET /`, `GET /assets/*`)

1. Vite compiles `frontend/src/` and `frontend/src/styles/` into `frontend/dist/` (`index.html` + hashed JS/CSS bundles in `frontend/dist/assets/`).
2. In production (and inside the Docker container), FastAPI mounts `frontend/dist/assets` at `/assets` and serves `frontend/dist/index.html` at `GET /`.
3. In local development, Vite's dev server (`localhost:5173`) proxies `/predict`, `/api/chat`, `/health`, `/ready`, `/live`, and `/model-info` to FastAPI (`127.0.0.1:8000`).

### 2.2 Placement Prediction Flow (`POST /predict`)

1. **Schema validation (`backend/app/schemas/prediction.py`):** Pydantic validates ranges against `LIMITS` from `app.ml.preprocessing` (`extra="forbid"`, `allow_inf_nan=False`). Out-of-range inputs return structured `HTTP 422` without echoing submitted values.
2. **Route & dependency injection (`backend/app/api/routes/prediction.py`):** Checks `runtime.ready` (returns `503` if artifacts are missing or invalid) and delegates to `PredictionService`.
3. **Preprocessing & variant selection (`backend/app/services/prediction_service.py`):**
   - `student_id` and `gender` are accepted for backward compatibility and strictly ignored (never passed to models, never logged, never returned).
   - `branch` is normalized via `clean_branch_value` (`UNKNOWN` if unrecognised).
   - Omitting `exam_score` selects the 8-feature `early` model; providing it selects the 9-feature `full` model.
4. **Inference, explanation & notices (`backend/app/ml/`):**
   - Runs `model.predict_proba(...)`.
   - Computes local two-point sensitivity (`explain_prediction_detail`) against the variant's reference student (explicitly labelled non-causal, non-additive, and not Shapley).
   - Evaluates input notices (`evaluate_input_warnings`: `unknown_branch`, `daily_hours_over_24`, `unusual_combination` via Mahalanobis distance).

### 2.3 AI Student Mentor Flow (`POST /api/chat`)

1. **Strict isolation:** `/api/chat` is completely decoupled from `/predict` and `ModelRuntime`. Prediction inputs, probabilities, and explanations are never automatically injected into mentor prompts.
2. **Rate limiting & validation:** `RateLimiter` enforces a per-process sliding window (`CHAT_RATE_LIMIT_PER_MINUTE`), and `ChatRequest` validates non-empty messages (`<= 2000` chars) and bounded session history (`<= 12` turns).
3. **Gemini SDK orchestration (`backend/app/services/mentor_service.py`):**
   - Reads `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL`, timeouts, and retry limits server-side from `app.core.config`.
   - Reuses a cached `google.genai.Client` per `(api_key, timeout_ms)`.
   - On `404` / `NOT_FOUND`, falls back across `[GEMINI_MODEL, GEMINI_FALLBACK_MODEL, gemini-2.5-flash]`.
   - On transient failures (`408`, `429` burst, `5xx`, network/timeout), retries with bounded exponential backoff + jitter and `Retry-After` support.
   - Fails fast on `401`/`403` (`invalid_api_key`), `400` (`invalid_request`), or daily quota exhaustion (`quota_exhausted`).
   - Logs privacy-safe diagnostics with `request_id`, `stage`, `model`, and secret redaction—never logging API keys or chat text.

## 3. ML Lifecycle & Read-Only Serving Guarantee

- **Serving code (`backend/app/`) never trains and never writes files.** It loads `backend/artifacts/` read-only through `app.ml.artifacts.load_artifacts()`, checking:
  1. Artifact presence & JSON syntax (`metadata.json`).
  2. Supported `artifact_schema_version`.
  3. Exact `scikit-learn` version and major `numpy` version match.
  4. SHA-256 checksums for `placement_full.joblib` and `placement_early.joblib`.
  5. Exact feature lists (verifying `gender` is never an input) and smoke-test scoring on the reference student.
  6. Decision threshold validity (`PLACEMENT_THRESHOLD*`).
- **Training (`backend/training/`)** is an explicit offline operation (`python backend/training/train_model.py`) that writes atomically and generates evaluation/fairness reports and charts under `docs/reports/`.

## 4. Frontend/Backend Boundary

- Frontend code communicates exclusively via typed service modules in `frontend/src/services/` (`healthService.ts`, `predictionService.ts`, `mentorService.ts`).
- `predictionService.ts` enforces `REQUEST_ORDER` so `gender` and `student_id` are never collected or sent.
- State and async workflows live in custom hooks (`usePlacementSimulator.ts`, `useMentorChat.ts`, `useTheme.ts`), keeping UI components presentational and testable.
