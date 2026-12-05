# Project Structure & Migration Map

## 1. Directory Layout

```text
Career_Bhaiya_UI/
├── backend/
│   ├── app/
│   │   ├── main.py                      # FastAPI factory (create_app), middleware, SPA serving
│   │   ├── api/
│   │   │   ├── dependencies.py          # Depends() providers for runtime, services, rate limiter
│   │   │   ├── error_handlers.py        # Privacy-safe 422, HTTP, and 500 handlers
│   │   │   └── routes/
│   │   │       ├── health.py            # GET /live, /ready, /health
│   │   │       ├── model_info.py        # GET /model-info
│   │   │       ├── prediction.py        # POST /predict
│   │   │       └── mentor.py            # POST /api/chat
│   │   ├── core/
│   │   │   ├── config.py                # Centralized env & path resolution (AppSettings)
│   │   │   ├── exceptions.py            # ArtifactError, CareerAssistantError
│   │   │   └── logging.py               # Logger setup, request IDs, secret redaction
│   │   ├── schemas/
│   │   │   ├── health.py                # LiveResponse
│   │   │   ├── mentor.py                # ChatMessage, ChatRequest, ChatResponse, SourceReference
│   │   │   └── prediction.py            # StudentData, Prediction, Explanation, Factor, InputNotice
│   │   ├── mentor/
│   │   │   ├── knowledge_loader.py      # Curated Markdown loader & heading/recursive chunker
│   │   │   ├── retriever.py             # Runtime FastEmbed, FAISS index, and BM25 retrieval
│   │   │   ├── prompts.py               # ChatPromptTemplate, delimiter sanitization & rules
│   │   │   ├── model_factory.py         # ChatGoogleGenerativeAI factory, client cache & errors
│   │   │   ├── session_store.py         # Bounded TTL session isolation store
│   │   │   └── pipeline.py              # LangChain retrieval, web search, and provider failover
│   │   ├── services/
│   │   │   ├── mentor_service.py        # CareerAssistantService facade over LangChain pipeline
│   │   │   ├── model_info_service.py    # /ready and /model-info payload builders
│   │   │   ├── prediction_service.py    # Prediction orchestration
│   │   │   └── rate_limiter.py          # Sliding-window memory-bounded RateLimiter
│   │   └── ml/
│   │       ├── artifacts.py             # Read-only artifact loader & CLI validator
│   │       ├── explanations.py          # Local two-point sensitivity & reference student
│   │       ├── input_checks.py          # Unusual input heuristics & notices
│   │       ├── preprocessing.py         # Cleaning policy, LIMITS, BRANCHES, feature_columns
│   │       └── thresholds.py            # Threshold resolution & binary decision helpers
│   ├── knowledge/                       # Curated Markdown guides (career_paths, skills, interview_preparation)
│   ├── scripts/
│   │   └── build_mentor_index.py        # Reproducible vector index builder CLI
│   ├── training/                        # Offline training, CV evaluation, fairness & reporting
│   │   ├── train_model.py
│   │   ├── data_audit.py
│   │   ├── fairness_audit.py
│   │   ├── modeling.py
│   │   ├── audit.py
│   │   ├── evaluation.py
│   │   ├── fairness.py
│   │   ├── reporting.py
│   │   ├── docs_render.py
│   │   └── fairness_render.py
│   ├── artifacts/                       # Saved .joblib models, metadata.json, reports, CSVs, mentor_index/
│   ├── tests/                           # Backend pytest suite
│   ├── requirements*.txt
│   └── constraints.txt
├── frontend/
│   ├── public/                          # Static public assets (favicon.svg)
│   ├── src/
│   │   ├── app/                         # App.tsx, AppLayout.tsx
│   │   ├── pages/                       # WorkspacePage.tsx
│   │   ├── components/
│   │   │   ├── common/                  # Icon, Sidebar, Navbar, StatusBanner, MarkdownRenderer, LoadingState, ToastContainer, ConfirmDialog, ErrorBoundary, ErrorAlert
│   │   │   ├── dashboard/               # OverviewDashboard, ModelSummaryBar
│   │   │   ├── explore/                 # DomainCompass, domainData
│   │   │   ├── mentor/                  # MentorStudio, PromptSidebar, MentorContextDrawer, ChatMessageList, ChatComposer, starterPrompts
│   │   │   ├── predictor/               # PlacementSimulator, StudentInputForm, SliderField, PredictionStage, SensitivityList, InputNotices, presets
│   │   │   ├── roadmap/                 # RoadmapView + CareerPlanAssistantPanel (AI plan review & approval)
│   │   │   ├── resources/               # ResourcesView (curated guides + saved workspace)
│   │   │   └── settings/                # SettingsView (theme, privacy consent, local data management)
│   │   ├── services/                    # Typed API clients (apiClient, healthService, predictionService, mentorService)
│   │   ├── hooks/                       # useTheme, useWorkspaceStore, usePlacementSimulator, useMentorChat
│   │   ├── types/                       # TypeScript domain, mentor, workspace, and prediction interfaces
│   │   ├── utils/                       # markdown, validation, formatters, storage
│   │   ├── styles/                      # tokens.css, layout.css, components.css
│   │   └── main.tsx
│   ├── tests/                           # Vitest + React Testing Library integration & unit tests + API fixtures
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
├── data/                                # Synthetic dataset CSV & data_audit_results.json
├── notebooks/                           # Exploratory & verification notebook (Placement_Analysis.ipynb)
├── docs/                                # Architecture, API, development, deployment docs + historical reports/
├── scripts/                             # Utility scripts (smoke_test.py, update_readme.py, build_frontend.py)
├── .github/workflows/                   # ci.yml & retrain.yml
├── Dockerfile                           # Multi-stage Node 22 + Python 3.12 serving build
├── render.yaml
├── pyproject.toml
├── .dockerignore
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

## 2. File Migration Map (Old Path → New Path)

| Old Path | New Path | Notes |
|---|---|---|
| `app.py` | `backend/app/main.py` + `api/` + `schemas/` + `services/` | Split monolithic app into layered modules |
| `placement/artifacts.py` | `backend/app/ml/artifacts.py` + `core/exceptions.py` | Read-only startup validation |
| `placement/data.py` | `backend/app/ml/preprocessing.py` | Shared cleaning & feature schema |
| `placement/input_checks.py` | `backend/app/ml/input_checks.py` | Input heuristics & notices |
| `placement/modeling.py` | `backend/app/ml/explanations.py` + `backend/training/modeling.py` | Split inference explanations from training pipelines |
| `placement/evaluation.py` | `backend/app/ml/thresholds.py` + `backend/training/evaluation.py` | Split lightweight threshold resolution from offline CV |
| `placement/career_assistant.py` | `backend/app/core/{config,logging,exceptions}.py` + `services/{mentor_service,rate_limiter}.py` | Separated config, logging, rate limiting, and Gemini orchestration |
| `placement/{audit,fairness,reporting,docs_render,fairness_render}.py` | `backend/training/` | Isolated offline audit/reporting code |
| `train_model.py`, `data_audit.py`, `fairness_audit.py` | `backend/training/` | Moved training entrypoints out of repository root |
| `models/*` | `backend/artifacts/*` | Preserved byte-for-byte model artifacts & reports |
| `requirements*.txt`, `constraints.txt` | `backend/requirements*.txt`, `backend/constraints.txt` | Co-located with backend |
| `student_performance_dataset.csv` | `data/student_performance_dataset.csv` | Co-located dataset |
| `docs/data_audit_results.json` | `data/data_audit_results.json` | Co-located data audit output |
| `Placement_Analysis.ipynb` | `notebooks/Placement_Analysis.ipynb` | Moved notebook out of root |
| `assets/*.png` | `docs/reports/assets/*.png` | Co-located report charts |
| `docs/*.md` | `docs/reports/*.md` | Preserved all audit/evaluation reports |
| `static/css/{tokens,layout,components}.css` | `frontend/src/styles/{tokens,layout,components}.css` | Single CSS source bundled by Vite |
| `frontend/src/App.tsx` | `frontend/src/app/App.tsx`, `AppLayout.tsx`, `pages/WorkspacePage.tsx` | Separated shell layout and page composition |
| `frontend/src/components/*.tsx` | `frontend/src/components/{common,dashboard,explore,mentor,predictor}/` | Feature-based component organization |
| `tests/*.py` | `backend/tests/*.py` | Updated imports & paths |
| `tests/frontend/fixtures/*.json` | `frontend/tests/fixtures/*.json` | Consolidated frontend test fixtures |

## 3. Intentionally Removed Files

| Removed File | Reason |
|---|---|
| `frontend/src/runtime/react-engine.ts` | Replaced custom React-like runtime with standard `react` 18 and `react-dom` 18 |
| `scripts/build_react_frontend.mjs` | Replaced custom Babel+CJS concatenator with canonical Vite production build (`frontend/vite.config.ts`) |
| `templates/index.html` | Eliminated manually synchronized duplicate HTML; FastAPI now serves `frontend/dist/index.html` directly |
| `frontend/src/styles/design-system.css` | Eliminated generated CSS duplicate; Vite bundles `frontend/src/styles/*.css` directly |
| `frontend/dist/assets/react-components.compiled.js`, `design-system.css` | Replaced by standard Vite hashed assets (`frontend/dist/assets/index-*.js`, `index-*.css`) |
| `tests/frontend/{frontend.test.mjs,package.json,package-lock.json,make_fixtures.py}` | Migrated all 15 behavioral tests into Vitest + React Testing Library (`frontend/tests/`) |
| `PHASE9_ENGINEERING_REPORT.md`, `PHASE9_1_ENGINEERING_REPORT.md` | Ad-hoc phase logs removed from repo root; superseded by structured docs in `docs/` |

## 4. Where to Implement New Changes (Developer Playbook)

| Task | Where to Implement |
|---|---|
| Add or modify a FastAPI endpoint | Define schemas in `backend/app/schemas/`, add service logic in `backend/app/services/`, wire thin route in `backend/app/api/routes/`, register router in `backend/app/main.py`. |
| Customize LangChain prompt, RAG or Gemini factory | Update `backend/app/mentor/{prompts,retriever,pipeline,model_factory,session_store}.py`; add/update curated Markdown in `backend/knowledge/` and rebuild index via `python backend/scripts/build_mentor_index.py`. |
| Modify placement predictor UI / inputs / explanations | Edit `frontend/src/components/predictor/`, `frontend/src/hooks/usePlacementSimulator.ts`, or `frontend/src/services/predictionService.ts` (keep `REQUEST_ORDER` isolated from `gender` and `student_id`). |
| Add a new workspace page or feature | Add feature components in `frontend/src/components/<feature>/`, state/persistence in `frontend/src/hooks/`, register navigation in `frontend/src/components/common/Sidebar.tsx` and `frontend/src/pages/WorkspacePage.tsx`. |
| Add backend or UI automated tests | Add backend tests in `backend/tests/` (or `backend/tests/mentor/`) and React Testing Library + Vitest specs in `frontend/tests/`. |
