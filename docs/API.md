# API Reference

The FastAPI service exposes health probes, model metadata, placement sensitivity predictions, and the independent LangChain-powered AI Student Mentor endpoint.

Interactive OpenAPI documentation is available at `GET /docs` when running the server.

## Endpoints

| Method & Path | Purpose | Status Codes |
|---|---|---|
| `GET /` | Serves the Vite React 18 production SPA (`frontend/dist/index.html`) | `200`, `503` (if not built) |
| `GET /live` | Process liveness probe | `200` |
| `GET /ready` | Artifact validation readiness probe | `200`, `503` |
| `GET /health` | Readiness probe (alias for `/ready`) | `200`, `503` |
| `GET /model-info` | Selected models, metrics with 95% CIs, reference student, thresholds | `200`, `503` |
| `POST /predict` | Placement probability, verdict, top sensitivities, input notices | `200`, `422`, `503`, `500` |
| `POST /api/chat` | Grounded AI Career Assistant with hybrid RAG and optional live web search (isolated from ML predictor) | `200`, `422`, `429`, `502`, `503`, `504` |
| `POST /api/chat/stream` | Server-Sent Events (SSE) streaming variant of `/api/chat` emitting `search`, `meta`, `token`, `done`, and `error` events | `200` (`text/event-stream`), `422`, `429`, `503` |
| `POST /api/career-plan` | Structured Learning & Career Action Plan generator for explicit student approval | `200`, `422`, `429`, `502`, `503`, `504` |
| `GET /api/mentor/status` | Public AI Assistant and RAG index readiness status (provider-agnostic) | `200` |
| `GET /api/internal/mentor-diagnostics` | Backend internal provider router & circuit-breaker diagnostics | `200` |
| `GET /api/knowledge` | Read-only curated Career Bhaiya knowledge guide catalog (filterable by `category`, `topic`) | `200` |
| `GET /docs` | Interactive OpenAPI Swagger UI | `200` |

## Prediction Contract (`POST /predict`)

### Request Body (`StudentData`)
- Required fields: `branch`, `study_hours` (0–12), `attendance` (0–100), `sleep_hours` (3–12), `internet_usage` (0–12), `assignments_completed` (0–20), `previous_score` (0–100), `extracurricular` (`"Yes"` or `"No"`).
- Optional: `exam_score` (0–100). Omitting `exam_score` selects the `early` model variant; providing it selects the `full` model variant.
- Ignored compatibility fields: `student_id` (validated format `[A-Za-z0-9_-]{1,64}` or integer if supplied) and `gender` are never used by the model, never logged, and never returned.
- Extra unknown fields and `NaN`/`Infinity` are rejected (`422` without echoing values).

### Notice Codes (`warnings`)
Valid but unusual inputs return `200` with informational `warnings` (`severity: "notice"`):
- `unknown_branch`: unrecognised branch mapped to `UNKNOWN`.
- `daily_hours_over_24`: `study_hours + sleep_hours + internet_usage > 24`.
- `unusual_combination`: squared Mahalanobis distance above training 99.9% chi-square threshold.

## AI Student Mentor Contract (`POST /api/chat`)

See [`AI_MENTOR_ARCHITECTURE.md`](AI_MENTOR_ARCHITECTURE.md) and [`KNOWLEDGE_BASE.md`](KNOWLEDGE_BASE.md) for pipeline and RAG details.

### Request Body (`ChatRequest`)
```json
{
  "message": "How can I prepare for a Data Analyst job?",
  "history": [
    { "role": "user", "content": "I am a final-year student." },
    { "role": "model", "content": "Which role are you targeting?" }
  ],
  "session_id": "optional_session_id"
}
```
- `message`: 1–2,000 non-whitespace characters.
- `history`: optional list of up to 12 turns (`role`: `"user"`, `"model"`, or `"assistant"`).
- `session_id`: optional 4–64 char identifier (`[A-Za-z0-9_-]{4,64}`) accepted for compatibility. Guest chat ignores the identifier and consumes only submitted history. Career plans reject session identifiers and history.
- `profile_context`: optional opt-in Career Profile context (`education_level`, `target_role`, `current_skills`, `career_goals`; `extra="forbid"`). Only sent when explicitly enabled in Settings and strictly isolated from placement predictor fields.
- `web_search`: optional `"auto"` (default — intelligent classifier decides), `"on"` (prefer live search), or `"off"` (disable web search for this turn).

### Response Body (`ChatResponse`)
```json
{
  "reply": "Start with SQL joins, CTEs, and window functions [1]...",
  "success": true,
  "grounding_mode": "knowledge_grounded",
  "execution_mode": "hybrid_rag_web",
  "search_status": "ok",
  "search_disclosure": null,
  "sources": [
    {
      "source_id": "kb-skills-roadmap",
      "title": "Technical Skills Roadmap for Analytics, SWE and ML",
      "category": "skills",
      "section": "Phase 1: Structured Data & SQL Fluency (Weeks 1–3)",
      "source_path": "skills/analytics_and_ml_roadmap.md",
      "score": 0.6412
    }
  ],
  "web_sources": [
    {
      "source_id": "web-1",
      "citation_index": 1,
      "source_type": "web",
      "title": "Official Search Reference",
      "category": "web_search",
      "source_path": "https://docs.tavily.com/documentation/api-reference/endpoint/search",
      "url": "https://docs.tavily.com/documentation/api-reference/endpoint/search",
      "domain": "docs.tavily.com",
      "published_date": "2026-11-28",
      "excerpt": "Registration window and syllabus details..."
    }
  ],
  "session_id": null
}
```

- `grounding_mode`: `"knowledge_grounded"` when curated documents met the similarity threshold, or `"general_guidance"` otherwise.
- `execution_mode`: `"llm_only"`, `"rag_only"`, `"web_only"`, or `"hybrid_rag_web"`.
- `search_status`: `"skipped"`, `"ok"`, `"empty"`, `"not_configured"`, `"timeout"`, `"rate_limited"`, or `"unavailable"`.
- `sources` / `web_sources`: empty lists (`[]`) when no matching curated guide or live web page was used.

### Error Codes (`error.code`)
- `422` `invalid_input`
- `429` `rate_limit_exceeded` / `quota_exhausted`
- `502` `provider_invalid_response`
- `503` `chat_not_configured` / `invalid_api_key` / `model_not_available` / `provider_unavailable`
- `504` `provider_timeout`

See [`reports/OPERATIONS.md`](reports/OPERATIONS.md) for the complete artifact startup error code table.


## Public guest mode

GET /api/runtime returns guest mode. GET /api/health summarizes the running process, configured assistant, retrieval mode, predictor and disabled account storage. GET /ready/assistant returns 200 for a configured assistant and available index, or 503 when degraded. Provider entitlement is checked separately. In the normal local application the auth, workspace and internal diagnostics routes are absent, including in OpenAPI. POST /api/chat, /api/chat/stream and /api/career-plan share admission limits. A full body above the configured cap receives 413, heavy traffic or an exhausted generation budget receives 429, and a stalled stream can end with a retryable error event after its initial 200.
