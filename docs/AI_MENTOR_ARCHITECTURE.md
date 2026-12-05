# AI Career Assistant Architecture (Semantic FAISS RAG + Live Web Search + Dual-Provider Failover)

Career Bhaiya provides students with academic support, career exploration, learning roadmaps, skill coaching, project guidance, and wellbeing support grounded in a curated knowledge base, optional live Internet search via Tavily Search API, and dual-provider resilience (Gemini primary + Groq automatic fallback). Search engine and LLM provider names (`Tavily`, `Gemini`, `Groq`) stay strictly internal to backend logs and `/api/internal/mentor-diagnostics`.

### Guest request lifecycle

In the local guest app, localStorage holds the transcript and the server validates only the supplied history. The browser sends up to ten recent messages plus a short extract of earlier constraints. The local hybrid retriever expands explicit follow-ups with recent context; web queries use the current question. One matching FastEmbed instance is initialized under a lock. Startup checks the corpus, passages, model and index dimensions. Cached query weights load on demand. If unavailable, BM25 serves current guides. No guest prompt is cached by session ID. Web citations are checked against the retrieved list. Seeing a reference does not establish that every claim follows from the cited passage.

The client and API enforce stream deadlines independently. A disconnected or stalled stream can retain a partial reply; Retry starts a fresh generation. Only retrieved web URLs and recognized web references pass the public answer filter. The UI shows passages behind curated suggestions. Claim-level factual accuracy still needs human evaluation. Curated and web excerpts are untrusted input.

## 1. End-to-End Request Architecture

```mermaid
flowchart LR
  FE["Frontend (React 18 SaaS UI)<br/>frontend/src/components/mentor/<br/>useMentorChat + mentorService"] -->|POST /api/chat or /api/chat/stream| ROUTE["FastAPI Mentor Route<br/>backend/app/api/routes/mentor.py<br/>ChatRequest validation + RateLimiter"]
  ROUTE --> SVC["Mentor Service<br/>backend/app/services/mentor_service.py<br/>CareerAssistantService (async/sync)"]
  SVC --> PIPE["LangChain Pipeline<br/>backend/app/mentor/pipeline.py<br/>Single RAG + Web Decision pass"]
  PIPE --> RET["Hybrid Retriever<br/>backend/app/mentor/retriever.py<br/>FastEmbed ONNX + FAISS IndexFlatIP + BM25"]
  PIPE --> WEB["Web Search Service<br/>backend/app/mentor/web_search.py<br/>Tavily API + Sanitizer + Domain filter"]
  PIPE --> ROUTER["Provider Router & Circuit Breaker<br/>backend/app/mentor/provider_router.py<br/>Cooldown + deadline state machine"]
  ROUTER -->|Primary| GEM["ChatGoogleGenerativeAI<br/>backend/app/mentor/model_factory.py"]
  ROUTER -->|Automatic Failover| GROQ["ChatGroq<br/>backend/app/mentor/model_factory.py"]
  GEM -->|StrOutputParser + Citations| RESP["Public Response<br/>ChatResponse (reply, grounding_mode, execution_mode, sources, web_sources)"]
  GROQ -->|StrOutputParser + Citations| RESP
```

## 2. Provider & Search Privacy Boundary

- Public endpoints (`/api/chat`, `/api/chat/stream`, `/api/career-plan`, `/api/mentor/status`) and HTTP error payloads never expose upstream vendor names (`Tavily`, `Gemini`, `Groq`), model IDs, or API key variable names (`TAVILY_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`) to end users.
- Live web search runs at most once per turn (before LLM failover) so primary and fallback models receive the exact same sanitized RAG + web context and inline `[1]`/`[2]` citation indices.
- If web search times out, hits API usage/rate limits, or is unconfigured while the assistant can still answer, the assistant answers honestly with a plain `search_disclosure` rather than inventing live URLs or facts.
- If all upstream LLM providers fail temporarily, the user sees a clean generic recovery message (`"The assistant is temporarily unavailable. Please try again in a moment."`).
- Detailed provider/model routing telemetry, web-search readiness, fallback counts, and circuit-breaker states are recorded in structured backend logs and `GET /api/internal/mentor-diagnostics`.

## 3. Failover State Machine & Streaming Safety

1. **Pre-stream / Non-streaming execution:**
   - Overload (`503`), transient server (`500`/`502`), network timeout (`408`/`504`), or rate limits (`429` / exhausted quota): bounded retry on primary provider, then seamless failover to fallback provider using the identical assembled prompt and retrieved RAG context.
   - Validation (`422`), invalid request (`400`), or policy/safety refusal: **never** triggers provider failover.
2. **SSE streaming (`/api/chat/stream`):**
   - If the primary fails **before any token is emitted**, failover proceeds cleanly.
   - If failure occurs **after partial tokens were delivered**, failover is blocked to avoid stitched output; a clean `stream_interrupted` event triggers the UI retry banner.

## 4. Strict Isolation from ML Placement Predictor & Auth DB

- `/api/chat`, `/api/chat/stream`, and `/api/career-plan` have **zero dependency** on `ModelRuntime`, `PredictionService`, `/predict`, or predictor feature sliders.
- Optional SQLite workspace persistence (`backend/app/db/database.py` + `WorkspaceService`) is isolated to `/api/auth/*` and `/api/workspace/*`.

## 5. Key Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | *(optional if Groq is set)* | Server-side Gemini API key |
| `GROQ_API_KEY` | *(optional fallback key)* | Server-side Groq API key |
| `TAVILY_API_KEY` | *(optional live web key)* | Server-side [Tavily](https://docs.tavily.com) API key (never exposed to browser; check usage quotas in Tavily dashboard) |
| `MENTOR_WEB_SEARCH_ENABLED` | `1` | Enable/disable live web search routing globally |
| `MENTOR_WEB_SEARCH_MAX_RESULTS` | `4` | Maximum web sources passed per request (bounded `1..6`) |
| `MENTOR_WEB_SEARCH_TIMEOUT_SECONDS` | `8` | Bounded per-request web search timeout (`2..20` seconds) |
| `MENTOR_WEB_SEARCH_MAX_EXTRACTS` | `1` | Maximum follow-up page extractions when snippets are short (`0..2`) |
| `MENTOR_EMBEDDING_PROVIDER` | `fastembed` | `fastembed` (384-d quantized ONNX + FAISS), `local` (TF-IDF), or `google_genai` |
| `MENTOR_EMBEDDING_MODEL` | `BAAI/bge-small-en-v1.5` | Neural embedding model ID |
| `FASTEMBED_CACHE_PATH` | OS temp / container cache | Cached ONNX model directory |
| `MENTOR_EMBEDDING_LOCAL_ONLY` | `0` (`1` in Docker) | Offline-only ONNX loading |
| `MENTOR_RETRIEVAL_MIN_SCORE` | `0.42` (`0.08` for `local`) | Minimum hybrid relevance threshold |
| `CAREER_BHAIYA_DB_PATH` | OS temp workspace DB path | SQLite database file path for optional auth/workspace sync |
