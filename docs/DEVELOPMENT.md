# Development Guide

## Prerequisites

- **Python 3.12** (verified environment matching `backend/constraints.txt` and `backend/artifacts/metadata.json`; the declared serving range is >=3.12,<3.13)
- **Node.js 22.12+** and **npm**

## 1. Backend Setup

### Windows PowerShell

Use Python 3.12.10 locally. The released model metadata records Python 3.12.3. The loader accepts the 3.12 patch series and checks the scikit-learn build version. Leave the Python 3.14 environment in this checkout untouched.

```powershell
if (!(Test-Path .venv312\Scripts\python.exe)) { py -3.12 -m venv .venv312 }
.\.venv312\Scripts\python.exe --version
.\.venv312\Scripts\python.exe -m pip install -r backend\requirements-dev.txt -c backend\constraints.txt
.\.venv312\Scripts\Activate.ps1
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

If activation is blocked, replace `python` with `.\.venv312\Scripts\python.exe` and `npm` with `npm.cmd` below. Use `python -m pytest` and `python -m ruff` from that environment. Installation is only needed once.

### Linux / macOS
```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt -c backend/constraints.txt
test -f .env || cp .env.example .env
```

Edit `.env` to set `GEMINI_API_KEY` (primary) and/or `GROQ_API_KEY` (automatic fallback) to test `/api/chat` against live providers. Verify configured provider keys and active Groq chat models safely with `python backend/scripts/check_providers.py`.

## 2. Frontend Setup

```bash
npm ci --prefix frontend
```

## 3. Running Locally (Development Mode)

Open the project folder in VS Code. Use two terminals at the project root. The normal app always starts as a guest, even with an older mode setting. Login and Register show Coming Soon in Settings. There is no account request or SQLite startup dependency.

For guest semantic search, the matching FastEmbed model must be in the cache. Docker handles this during build. For a fresh native install, run the following once in PowerShell with an internet connection:

```powershell
$env:PYTHONPATH = "backend"
python -c "from app.core.config import resolve_fastembed_cache_dir; from fastembed import TextEmbedding; list(TextEmbedding('BAAI/bge-small-en-v1.5',cache_dir=str(resolve_fastembed_cache_dir())).embed(['career']))"
```

The shipped index needs no rebuild. Run backend and frontend dev servers in two terminals:

**Terminal 1 (FastAPI backend on port 8000):**
```powershell
# Windows PowerShell
$env:PYTHONPATH = "backend"
python -m app.ml.artifacts
python -m uvicorn app.main:app --app-dir backend --no-proxy-headers
```
```bash
# Linux / macOS
PYTHONPATH=backend python -m app.ml.artifacts
python -m uvicorn app.main:app --app-dir backend --no-proxy-headers
```

**Terminal 2 (Vite dev server on port 5173 with hot reload & API proxy):**
```bash
npm run dev --prefix frontend -- --host 127.0.0.1 --strictPort
```
Open `http://127.0.0.1:5173` during frontend development.

## 4. Production Build & Single-Server Serving Locally

To serve the compiled React 18 SPA directly from FastAPI on `http://127.0.0.1:8000`:

```bash
npm run build --prefix frontend
python -m uvicorn app.main:app --app-dir backend --no-proxy-headers
```

(`python scripts/build_frontend.py` is also available as a cross-platform wrapper around `npm run build --prefix frontend`.)

## 5. Testing & Linting

```bash
# Python lint & backend/ML tests
ruff check .
python -m pip check
python -m pytest -q -rs -k "not test_docker_image_builds_and_serves"

# Frontend typecheck, unit/integration tests, and production build
npm audit --prefix frontend
npm run lint --prefix frontend
npm run typecheck --prefix frontend
npm test --prefix frontend
npm run build --prefix frontend
```

## 6. AI Career Assistant Semantic FAISS Index

Career Bhaiya uses a prebuilt hybrid vector index (`FastEmbed BAAI/bge-small-en-v1.5` + `FAISS IndexFlatIP` + BM25) at `backend/artifacts/mentor_index/` generated from `backend/knowledge/`. For a read-only check with cached weights, run:

```bash
python backend/scripts/build_mentor_index.py --check-only --evaluate
```

A missing, stale or incompatible vector index uses BM25 from current guides. Missing weights degrade to BM25 at first query. Check `/api/health` after a query. For a durable cache, set `FASTEMBED_CACHE_PATH` to an absolute writable path in `.env` before the one-time download above. Restart after restoring weights. Rebuild deliberately only after editing guides, preferably into a separate directory for review. The following command replaces the mentor index:

```bash
python backend/scripts/build_mentor_index.py --verify --evaluate
```

## 7. Optional Model Retraining & Audits

Training is strictly offline and never runs at API startup:

```bash
python backend/training/train_model.py                      # standard profile (updates artifacts, charts, reports)
python backend/training/train_model.py --profile quick      # faster experiment run
python backend/training/data_audit.py                       # regenerate data/data_audit_results.json
python backend/training/fairness_audit.py                   # regenerate fairness report & docs
python scripts/update_readme.py                             # sync the generated model summary
```

## 8. Guest privacy and recovery

Guest data belongs to one browser profile and site origin. Ports 5173 and 8000, different host names and other devices have separate storage. Browser storage may fail, fill up or be erased. Private sessions may disappear on close. Other people using the profile can see your history. There is no cloud backup. The full conversation is local. Up to ten recent complete turns and a short selection of earlier excerpts go to the AI provider. Profile sharing is optional. Predictor inputs are separate.

- In Assistant open Conversations and choose **Export chat history**. The JSON file is readable text. Move it somewhere private. Import is currently unavailable.
- A conflict preserves the stale tab in memory. Export it, then reload to view the saved version. Copy over missing work manually. On quota failure free space and use **Retry save**. For invalid chat records export the original and the readable copy before confirming **Repair**.
- Settings → **Clear chat history** removes chats and mentor activity. Saved replies and exported files are separate. On shared computers clear the whole workspace, close all other tabs and check for storage errors. Clear site data for this origin if necessary.

## 9. Local AI limits and troubleshooting

Keep at least one provider key in the root `.env`. Gemini is primary. Groq may take over before output begins. Neither can guarantee a factual answer. `TAVILY_API_KEY` enables optional live search. Auto uses the current question to decide whether to search, On requests a search and Off disables it. Search queries can leave your device. A failed search cannot verify current information.

`/live` checks the process. `/ready` and `/health` check the predictor. `/api/health` shows provider configuration, retrieval backend, predictor readiness and disabled account storage. These checks do not contact paid services. `/ready/assistant` includes retrieval availability. A configured key may still lack quota or access.

Defaults per process are 15 requests per client IP per minute, two generations in flight, 262144 request bytes, 150 daily generation attempts and 24 daily search credits. Retries and fallback count toward the attempt allowance. See `.env.example`. Keep Uvicorn on loopback with proxy headers disabled. Vite users share the proxy IP. Wait a minute for the rate window or restart your own test server to reset process counters. This never resets provider quotas or browser history. A browser stream waits up to 45 seconds for its first event, 30 seconds between events and 75 seconds in total. Server bounds are 40/25/65 seconds.

For the optional Docker test, use `python -m pytest -q -rs` when the Docker engine is running. CI checks pinned Python dependencies separately with pip-audit. Ordinary local use needs no Docker engine.
