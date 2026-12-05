# Career Bhaiya V3 — Comprehensive SaaS Product Audit

**Phase 1 — read-only audit**  
Prepared December 3, 2026, Asia/Calcutta.  
Project root — `C:\Users\samik\Downloads\Career_Bhaiya_UI`.

## Scope and audit controls

This report covers the current repository, installed dependencies, local build, automated tests, isolated API probes, and Edge browser checks. Earlier implementation reports supplied context. The results below were executed for this audit.

Only this report was added to the repository. The audit production build, SQLite databases, test outputs, and screenshots were written to an OS temporary directory. Python bytecode and pytest cache writes were disabled. The audit server used port 8877 and a newly created scratch database. Existing user records were outside the probes. No packages were installed or upgraded.

Paths below are relative to the project root. A source finding is distinguished from a controlled reproduction. Recommendations await approval and have not been implemented.

## A. Executive Summary

### Overall project health

The eight-workspace application is locally functional. TypeScript, the production build, all 26 frontend tests, and 365 backend tests passed. Two backend tests skipped for host-specific reasons. The expected React, TypeScript, Vite, FastAPI, SQLite, LangChain, Gemini, Groq, FastEmbed, FAISS, BM25, Tavily, and Framer Motion technologies are present.

The design is cohesive and the controls are connected to real state and services. Public multi-user release needs additional work on persistence conflicts, conversation retention and size limits, runtime history ownership, authentication abuse protection, and dependency advisories.

### Major strengths

- Modular frontend features and layered backend routers, schemas, services, and ML implementation.
- Validated model artifacts, explicit feature ordering, and synthetic-data disclosures.
- Transactional SQLite operations, user-scoped records, foreign keys, and hashed session tokens.
- Persisted hybrid retrieval with metadata and executable source-retrieval evaluation.
- Bounded provider retries and prevention of switching providers after partial streamed output.
- Responsive navigation, useful empty states, safe Markdown rendering, and reduced-motion support.
- Broad automated regression coverage.

### Major risks and blockers

The highest-priority findings are stale account overwrites, silent conversation pruning, long-chat synchronization failure, unowned runtime chat context, missing auth throttling, ephemeral deployment storage, and development-tool advisories.

No directly demonstrated CRITICAL production exploit was established. npm reports two critical dependency entries with conditional development/test execution exposure. Those ratings do not demonstrate a critical exploit in the static production bundle. HIGH findings should be resolved before a public multi-user release.

## B. Architecture Overview

| Area | Actual implementation |
| --- | --- |
| Frontend entry | `frontend/index.html` → `src/main.tsx` → `app/App.tsx` → `pages/WorkspacePage.tsx` |
| Routing | Eight hash-selected workspaces using the sidebar navigation registry |
| Shell | AppLayout, Sidebar, Navbar, command palette, dialogs, startup loader, pointer follower |
| State | useWorkspaceStore, useMentorChat, usePlacementSimulator, useTheme |
| Services | Shared typed JSON client, mentor SSE client, workspace/prediction/health services |
| Backend entry | `backend/app/main.py`, create_app and ASGI app |
| API | Health, model information, predictor, mentor, and workspace/auth routers |
| Database | WorkspaceDatabase, three numbered migrations, WorkspaceService |
| AI | Mentor service, LangChain pipeline, hybrid retriever, search service, provider router |
| ML | ModelRuntime, PredictionService, artifact metadata, fitted scikit-learn pipelines |
| Offline tools | Training, evaluation, fairness/data audits, documentation generation, index building |
| Deployment | Multi-stage Dockerfile, Render blueprint, GitHub Actions |
| Tests | Four frontend files plus backend API, ML, persistence, provider, RAG, deployment, and documentation modules |

Static inspection parsed 60 application/training/script Python modules without syntax failures. A relative-import scan covered 65 frontend modules, finding no missing targets or static import cycles. This scan does not prove the absence of dynamic-import or Python runtime cycles.

Resources is lazy loaded. Other primary views and shared vendors form the initial dependency graph. Vite proxies API calls during development. FastAPI serves the compiled SPA.

### Authentication and persistence

Session authentication uses random tokens, hashed token storage, PBKDF2 password hashes, and an HttpOnly/SameSite cookie. A workspace-owner header detects identity changes. The frontend hydrates account data before synchronization and serializes writes within one browser instance.

| Data | Guest storage | Account storage and limits |
| --- | --- | --- |
| Profile and consent | Browser | SQLite profile |
| Selected roadmap | Browser | SQLite profile |
| Milestones/completion | Browser | SQLite tasks, whole-section replacement |
| Saved guides/replies/items | Browser | SQLite resources and insights |
| Conversations | Browser | SQLite JSON snapshots, UI retains 20, API permits 40 |
| Theme | Browser preference | Synced profile preference |
| Streaming preference | Browser | Remains browser-local |
| Search mode | Current hook state | Resets on remount |
| Activity | Browser | Current client state, no account activity-history API |

Placement-snapshot storage exists in the schema. This does not establish an implemented prediction-history interface.

### AI, retrieval, and ML

Curated Markdown is loaded and chunked with metadata. FastEmbed supplies vectors, FAISS similarity and BM25 supply hybrid retrieval, and selection deduplicates chunks/sources. The supplied index has 12 documents and 72 chunks. Certain stale/missing-index conditions can trigger in-memory rebuilding.

LangChain assembles history, profile context, retrieved guides, and optional untrusted Tavily material. Gemini is the primary generation provider and Groq is the configured fallback. Provider circuit state, rate limiting, and runtime history are process-local.

The predictor has full and early Logistic Regression variants. The full variant includes the exam-score feature. Inference explicitly orders DataFrame columns from artifact metadata. Loading validates checksums, schema, versions, and thresholds. Training is separate from serving.

### Security baseline

Positive controls include parameterized SQL, rollback, cascading foreign keys, password hashing, hashed session tokens, HttpOnly cookies, restricted configured CORS origins, structured exceptions, bounded input fields, sanitized retrieved text, safe Markdown links, and security headers. No upload endpoint was found in the inspected route set.

## C. Findings Register

Effort estimates include focused correction and regression verification, excluding rollout. All paths are relative to the project root above.

### CB-A01 — Stale snapshots overwrite newer account data

- **Category / severity** — Persistence / HIGH.
- **Files / symbols** — `backend/app/services/workspace_service.py`, replace_roadmap, replace_saved, replace_conversations. `frontend/src/hooks/useWorkspaceStore.ts`, save.
- **Evidence** — Replacement deletes the user's section and inserts the supplied snapshot without revision checks. A new-task write returned 200. A subsequent stale empty snapshot returned 200 and left zero tasks.
- **Reproduction** — Open an account in two tabs. Save a task in one, then save an older snapshot from the other.
- **Impact** — Silent loss of newer milestones, saved items, or conversations.
- **Recommendation / effort** — Add revision-aware writes and conflict recovery while retaining unsaved work. 2–4 days.

### CB-A02 — Creating a conversation silently prunes older work

- **Category / severity** — Retention / HIGH.
- **Files / symbols** — `frontend/src/hooks/useMentorChat.ts`, createNewSession. `backend/app/services/workspace_service.py`, replace_conversations.
- **Evidence** — New sessions use `[fresh, ...prev].slice(0, 20)`. The resulting list can replace the account's remote snapshot.
- **Reproduction** — Retain 20 conversations containing messages, then create another.
- **Impact** — Oldest content disappears without an explicit deletion decision.
- **Recommendation / effort** — Use visible retention limits, archival/pagination, or explicit user consent. Coordinate with CB-A01. 1–2 days.

### CB-A03 — Long conversations exceed the save contract

- **Category / severity** — API contract / HIGH.
- **Files / symbols** — `backend/app/schemas/workspace.py`, WorkspaceConversationPayload.messages. `frontend/src/hooks/useMentorChat.ts`, updateSessionMessages. `frontend/src/services/workspaceCodec.ts`, encodeConversations.
- **Evidence** — API permits at most 80 messages. UI messages grow without that limit. An isolated 81-message snapshot returned 422.
- **Reproduction** — Continue a signed-in chat past 80 messages.
- **Impact** — Later messages fail to persist. One over-limit conversation can reject synchronization for the section.
- **Recommendation / effort** — Align limits with explicit continuation/archive behavior, or persist messages incrementally. 1–2 days.

### CB-A04 — Runtime chat context has no owner namespace

- **Category / severity** — Privacy / HIGH.
- **Files / symbols** — `backend/app/mentor/session_store.py`, SessionHistoryStore.resolve_history. `backend/app/mentor/pipeline.py`, _validate_and_plan. `backend/app/api/routes/mentor.py`, chat routes.
- **Evidence** — The process cache is keyed by caller-supplied session ID. Empty client history falls back to cached turns. Chat routes lack account ownership checks. A standalone store probe recovered two stored turns using only the same ID.
- **Reproduction** — Reuse a known ID with empty history on the worker holding its cached context.
- **Impact** — A known or disclosed ID can reuse someone else's context. SQLite account isolation does not protect this separate cache.
- **Recommendation / effort** — Bind context to authenticated principals or validated server-issued guest capabilities. Define deletion/logout behavior. 1–2 days.
- **Boundary** — No real student's context or live provider was used to demonstrate extraction.

### CB-A05 — Authentication lacks dedicated abuse throttling

- **Category / severity** — Security / HIGH.
- **Files / symbols** — `backend/app/api/routes/workspace.py`, login_account/register_account. `backend/app/services/workspace_service.py`, login_user.
- **Evidence** — Auth routes do not use the chat limiter. Eighteen sequential incorrect-password attempts against a scratch account all returned 401, with no 429.
- **Reproduction** — Repeatedly submit incorrect credentials to a controlled account.
- **Impact** — Password guessing and password-hash CPU consumption lack application-level throttling.
- **Recommendation / effort** — Account/IP controls, registration limits, and monitoring, backed by shared state when using multiple workers. 1–2 days.

### CB-A06 — Storage defaults do not ensure durable hosted accounts

- **Category / severity** — Deployment/data loss / HIGH.
- **Files / symbols** — `backend/app/core/config.py`, default_workspace_db_path. `render.yaml`. `Dockerfile`, workspace volume.
- **Evidence** — The default local database is in OS temporary storage. The free Render blueprint has no attached persistent disk. A declared Docker volume does not establish persistence on a hosting platform.
- **Reproduction** — Replace an instance using ephemeral storage.
- **Impact** — Accounts and workspace data can disappear after cleanup or redeployment.
- **Recommendation / effort** — Explicit durable storage, backups, restore drills, and a configured data path. 0.5–1 day plus hosting work.
- **Boundary** — No deployment was replaced or destroyed during this audit.

### CB-A07 — Development and test dependency advisories

- **Category / severity** — Dependency security / HIGH.
- **Files / symbols** — `frontend/package.json`, `frontend/package-lock.json`.
- **Evidence** — npm audit reported six affected package entries, with two critical, one high, and three moderate. Packages include Vite, Vitest, tinypool, esbuild, vite-node, and the Vitest mocker. Reported advisory identifiers include GHSA-5xrq-8626-4rwp and GHSA-5gmw-xhrv-c9v3. Production-only audit reported zero.
- **Reproduction** — `npm.cmd --prefix frontend audit --json`.
- **Impact** — Conditional developer/test-server file-access or execution risks. Registry ratings do not establish exposure of the deployed static bundle.
- **Recommendation / effort** — Select patched supported versions, review migration requirements, update the lockfile, and rerun regressions. Keep tooling private. 1–3 days.
- **Boundary** — No dependency was installed, upgraded, or exploited.

### CB-A08 — Accepted timestamps can break restoration

- **Category / severity** — Validation / MEDIUM.
- **Files / symbols** — `backend/app/schemas/workspace.py`, timestamp/updated_at. `frontend/src/services/workspaceCodec.ts`, restoreWorkspace.
- **Evidence** — Integer timestamps have no date-range bound. A value of `10**25` was accepted and returned with 200. Restoration calls `new Date(value).toISOString()`, which throws outside JavaScript's date range.
- **Reproduction** — Save an out-of-range timestamp, then hydrate the account.
- **Impact** — One malformed conversation can prevent workspace restoration.
- **Recommendation / effort** — Bound API timestamps and guard malformed legacy records. 0.5–1 day.

### CB-A09 — Duplicate IDs produce server errors

- **Category / severity** — API validation / MEDIUM.
- **Files / symbols** — `backend/app/schemas/workspace.py`, sync request lists. `backend/app/services/workspace_service.py`, replacement methods.
- **Evidence** — Two identical task IDs in one valid-looking request passed list validation and returned 500 at the database uniqueness constraint.
- **Reproduction** — Submit the same task twice in one roadmap snapshot.
- **Impact** — An input defect becomes a server failure and prevents saving.
- **Recommendation / effort** — Validate uniqueness and return a structured 422 or conflict. Review saved and conversation IDs too. 0.5 day.
- **Boundary** — Transaction rollback preserved integrity in the scratch database.

### CB-A10 — Streaming has no client idle deadline

- **Category / severity** — AI reliability / MEDIUM.
- **Files / symbols** — `frontend/src/services/mentorService.ts`, streamMentorMessage. `frontend/src/hooks/useMentorChat.ts`, request controller.
- **Evidence** — SSE uses the manual cancellation signal and awaits reader.read without an independent idle/startup deadline. The JSON client's timeout does not cover this path.
- **Reproduction** — A connection opens but stops sending events without closing.
- **Impact** — Busy state can persist until Stop, cleanup, or transport failure.
- **Recommendation / effort** — Compose cancellation with bounded deadlines, retaining partial text. 0.5–1 day.
- **Boundary** — Source-confirmed; no indefinitely stalled service was left running.

### CB-A11 — Readiness omits account storage

- **Category / severity** — Operations / MEDIUM.
- **Files / symbols** — `backend/app/api/routes/health.py`. `backend/app/services/model_info_service.py`, build_readiness_payload. `backend/app/api/dependencies.py`, get_workspace_service.
- **Evidence** — Readiness checks models. Unavailable persistent storage separately makes account routes return 503.
- **Reproduction** — Valid models with unavailable writable account storage.
- **Impact** — Health checks can pass while accounts are unavailable.
- **Recommendation / effort** — Subsystem readiness and an explicit rollout gate for durable account storage. 0.5–1 day.

### CB-A12 — Transition timeout during responsive verification

- **Category / severity** — UI reliability / LOW.
- **Files / symbols** — `frontend/src/pages/WorkspacePage.tsx`, startViewTransition navigation.
- **Evidence** — The 64-case run recorded “Transition was aborted because of timeout in DOM update. DOM update timed out.” A separate 24-navigation run had no page errors.
- **Reproduction** — Intermittent during route verification alongside other checks.
- **Impact** — An animation failure and diagnostics noise under load. Persistent route failure was not established.
- **Recommendation / effort** — Handle transition rejection with direct-navigation fallback. 0.5 day.

### CB-A13 — Supported Python environments are ambiguous

- **Category / severity** — Reproducibility / MEDIUM.
- **Files / symbols** — `pyproject.toml`, requires-python. `backend/artifacts/metadata.json`. `.venv/pyvenv.cfg`.
- **Evidence** — Declared Python >=3.11, artifact build 3.12.3, existing .venv 3.14.4. Artifact validation passed under both, with a warning under 3.14.4. The audit suite used 3.12.3.
- **Impact** — Setup and test behavior can differ across accepted environments.
- **Recommendation / effort** — Align supported versions, setup guidance, CI, and compatibility expectations. 0.5 day.
- **Boundary** — No inference failure under 3.14.4 was demonstrated.

### CB-A14 — Mismatched indexes can repeat startup embedding work

- **Category / severity** — Performance / MEDIUM.
- **Files / symbols** — `backend/app/mentor/retriever.py`, create_default_retriever.
- **Evidence** — Some stale/missing-index and provider-mismatch paths rebuild an in-memory index without persisting the result.
- **Impact** — Each fresh process under the same mismatch can repeat embedding work and model initialization.
- **Recommendation / effort** — Validate/rebuild offline and explicitly configure production fallback. 1 day.
- **Boundary** — The supplied matching index loaded successfully. Startup latency was not benchmarked.

### CB-A15 — Release automation leaves reproducibility/scanning gaps

- **Category / severity** — Maintenance / LOW.
- **Files / symbols** — `.github/workflows/ci.yml`, frontend job. `frontend/package.json`.
- **Evidence** — CI uses npm install rather than npm ci. There is no frontend lint script. Reviewed CI lacks a demonstrated dependency-audit step. Local pip_audit is absent.
- **Impact** — Lockfile drift and missed dependency regressions.
- **Recommendation / effort** — Deterministic installs and pinned lint/security checks after tooling selection. 0.5–1 day.

### CB-A16 — Large orchestration modules and unused helper

- **Category / severity** — Architecture / INFO.
- **Files / symbols** — `backend/app/mentor/pipeline.py` (1,160 lines), `retriever.py` (986). `frontend/src/hooks/useMentorChat.ts` (590), `useWorkspaceStore.ts` (483). `frontend/src/utils/markdown.ts`, parseInlineMarkdown.
- **Evidence** — Parallel sync/async orchestration increases review burden. The inline parser has no discovered caller, while ReactMarkdown handles rendering.
- **Impact** — Higher maintenance cost and risk of divergent paths.
- **Recommendation / effort** — Consolidate only behind behavioral tests and remove proven unused helpers. 1–3 days, lower priority.

### CB-A17 — Storage and operations copy remains inconsistent

- **Category / severity** — UX/documentation / LOW.
- **Files / symbols** — `frontend/src/components/common/ErrorBoundary.tsx`, fallback. `frontend/src/components/settings/SettingsView.tsx`, data controls. `docs/DEPLOYMENT.md`, concurrency guidance.
- **Evidence** — Error fallback promises notes remain safe in browser storage, including account failures. Settings describes local categories. Deployment text calls serving read-only despite writable account routes.
- **Impact** — Users/operators can misunderstand durability and storage behavior.
- **Recommendation / effort** — Match wording to guest/account state and distinguish artifact reads from database writes. 0.5 day.

## D. Test Results

### Checks executed for this audit

| Check | Command or method | Status | Actual evidence and limits |
| --- | --- | --- | --- |
| Python syntax scan | ast.parse on app/training/script files | Passed | 60 modules, no syntax failures |
| Frontend imports | Resolve relative imports and static cycles | Passed | 65 modules, no missing targets or detected cycles |
| TypeScript | npm --prefix frontend run typecheck | Passed | tsc --noEmit, exit 0 |
| Production build | Installed Vite CLI, frontend config, temporary outDir | Passed | 772 modules, 4.14 seconds |
| Frontend tests | npm --prefix frontend test -- --cache=false | Passed | 26 tests, 4 files, 12.95 seconds |
| Frontend lint | Existing Oxlint 1.96.0, JSON format | Passed | 70 files, 96 rules, zero diagnostics |
| Ruff | .venv Python -m ruff check --no-cache . | Passed | All checks passed |
| Backend suite | Python 3.12.3 -m pytest -q -rs -p no:cacheprovider --basetemp TEMP | Passed with skips | 365 passed, 2 skipped, 165.97 seconds |
| Docker smoke | Existing pytest test | Skipped | Docker unavailable |
| Privilege-drop check | Existing pytest test | Skipped | Required operation unavailable on Windows |
| Artifact validator | -m app.ml.artifacts in both environments | Passed with warning | 3.12.3 clean, 3.14.4 compatibility warning |
| Persisted RAG | evaluate_index on the existing index, no rebuild | Passed | 9/9 expected-source hits in retrieved sets |
| Full npm audit | npm --prefix frontend audit --json | Findings | 6 affected entries, exit 1 |
| Production npm audit | npm --prefix frontend audit --omit=dev --json | Passed | Zero reported findings |
| Python vulnerability scan | Check pip_audit availability | Blocked | Tool absent; installing packages prohibited |
| Configured-secret scan | Exact matches against configured secrets | Passed within scope | 154 source/build/docs files, zero matching paths |
| Auth abuse probe | HTTP against scratch account | Findings | 18 incorrect logins, all 401 |
| Long-chat probe | Temporary-account 81-message snapshot | Findings | 422 |
| Timestamp probe | Temporary-account out-of-range timestamp | Findings | Accepted/returned with 200 |
| Stale-write probe | New task then old empty snapshot | Findings | Both 200, section empty |
| Duplicate-ID probe | Duplicate task IDs in one snapshot | Findings | 500, database still consistent |
| Runtime history probe | Isolated SessionHistoryStore | Findings | Unowned reused ID resolved 2 turns |
| SQLite | Read-only connection to scratch database | Passed | integrity_check ok, zero foreign-key violations |
| Responsive browser | Edge, 8 routes x 8 widths | Layout passed with error | 64 cases, no detected overflow, one transition timeout |
| Repeat navigation | Edge, 24 route clicks | Passed | No page errors |
| Touch mobile menu | Mobile/touch Edge context at 390x844 | Passed | Drawer x=0, width 264, cursor hidden |
| Live providers/search | Credential-bearing calls | Skipped | External credentials/services required; mocked integration tests ran |
| Hosted deployment/load | Infrastructure-dependent verification | Blocked | No deployment target or load test conducted |

The build used the same installed Vite configuration with its output redirected outside the repository. The existing production dist was left intact.

Automated tests cover API validation, account isolation/restoration, placement inference, retrieval metadata, stale-index recovery, provider failure/fallback, streaming interruption, web-source rendering, theme/navigation, and error states. They do not establish live external-service availability.

The current full-suite total differs from earlier reports because the current source includes additional tests. Earlier 362-pass results were not substituted for this audit's 365-pass run.

### Retrieval quality

Direct evaluation of the supplied persisted index returned 9 total queries, 9 hits, and hit_rate 1.0. The expected source appeared somewhere in the retrieved set. For the SQL interview query, the top source differed from the expected source, although the expected guide was included.

This is a narrow nine-query internal benchmark. It does not establish broad semantic quality, adversarial robustness, or citation entailment. Existing tests also cover metadata filtering, an out-of-domain example, deduplication, and empty retrieval.

### Build sizes

| Output | Raw | Gzip |
| --- | --- | --- |
| Application JS | 171.43 KB | 51.29 KB |
| React vendor | 133.94 KB | 43.13 KB |
| Motion vendor | 162.54 KB | 55.51 KB |
| Markdown vendor | 167.78 KB | 50.92 KB |
| Resources chunk | 9.14 KB | 3.12 KB |
| CSS | 91.85 KB | 17.74 KB |
| Matterhorn WebP | 66.08 KB | Not measured |

These are emitted file sizes, not Core Web Vitals, network timing, memory, throughput, or frame-rate measurements.

### Browser coverage

The audit tested 360, 390, 430, 768, 1024, 1366, 1440, and 1920 pixels. It exercised all eight routes, sidebar collapse, command search, theme switching, hover cursor context, mobile navigation, and Escape dismissal.

The first matrix ran alongside other checks and recorded one transition timeout. The separate repeat-navigation probe did not reproduce it. This distinction is retained in CB-A12.

Desktop and settled mobile screenshots were visually inspected. An initial mobile capture was taken before drawer animation settled, so a second capture waited for completion. The settled drawer was fully visible, at x=0. Touch emulation hid the custom cursor.

Full screen-reader certification, exhaustive color-contrast measurement, Safari/Firefox testing, and physical-device performance remain unverified.

## E. Risk Assessment

| Risk family | Assessment |
| --- | --- |
| Data loss | HIGH. Snapshot overwrite, silent retention, long-chat rejection, and ephemeral storage. |
| Security | HIGH for public exposure. Auth abuse protection, runtime context ownership, and developer-tool exposure require action. |
| Backend | MEDIUM. Strong test baseline, with validation and readiness gaps. |
| AI reliability | MEDIUM. Thoughtful fallback/partial-stream handling, with ownership and client deadline gaps. Live availability untested here. |
| Performance | Insufficient measurement for a production capacity claim. Repeated rebuilding and whole-section synchronization are specific scaling concerns. |
| Deployment | HIGH until persistence, readiness semantics, container execution, and hosting are verified. |

### Database and resource behavior

SQLite uses per-operation connections, foreign-key enforcement, transactions, and a 15-second connect timeout. Migration startup uses BEGIN IMMEDIATE. Bulk sync rewrites sections. Password verification occurs within a database transaction.

These are concrete possible contention points under concurrent use. This audit did not measure sustained throughput or demonstrate lock exhaustion. The scratch database remained internally consistent after malformed input.

Runtime history, chat rate limiting, and provider circuit state are per process. Additional workers change aggregate rate limits and cache locality. The user-specific SQLite data model does not solve shared-runtime ownership or distributed abuse control.

### Security and credentials

No configured private key appeared in the sampled 154 source/build/docs files. Values were never printed. There is no Git metadata in the downloaded directory, so commit tracking and historical exposure cannot be established.

SQL values are parameterized. Markdown uses ReactMarkdown with safe URL handling and no arbitrary raw-HTML plugin found in the inspected implementation. Retrieved text is sanitized and placed in untrusted prompt context. Those controls reduce injection exposure without proving every model will ignore every malicious webpage instruction.

CORS uses a configured origin list and excludes wildcard origins. Authentication cookies are HttpOnly and SameSite Lax, with Secure determined from request scheme. Reverse-proxy trust and actual hosted HTTPS behavior were not exercised.

No upload surface was found. No production dependency exploit, penetration test, or authentication bypass was executed.

### Documentation and deployment

README, environment examples, requirements/constraints, lockfile, Dockerfile, Render configuration, CI, health routes, and development/API documentation were inspected. Local run commands correspond to the serving entry point. Existing .venv differs from the model-build interpreter and emits a warning, as recorded in CB-A13.

Docker includes the curated knowledge directory and a writable account-volume location. Container construction preloads embedding weights. Neither successful container execution nor host-volume durability was established in this audit. The Render blueprint lacks a persistent disk.

## F. Prioritized Remediation Roadmap

**Phase 2 requires explicit user approval.**

| Group | Findings | Sequence and dependency |
| --- | --- | --- |
| 1. Critical fixes | No demonstrated CRITICAL application finding | Immediately reassess conditional advisory exposure if tooling is reachable publicly. |
| 2. High-priority fixes | CB-A01 through CB-A07 | Protect storage/ownership first. Align retention and message limits with revision-aware writes. Patch tooling in a separate tested dependency change. |
| 3. Functional fixes | CB-A08, A09, A10, A11 | Bound timestamps, validate IDs, add stream deadlines, and expose subsystem readiness. Include recovery for malformed legacy state. |
| 4. UI/UX improvements | CB-A12, A17 and feedback for A02/A03 | Handle transition failure and communicate sync/retention correctly after persistence behavior is settled. |
| 5. Performance improvements | CB-A14, snapshot scaling, process-local limiting | Validate indexes offline and measure startup, write concurrency, and requests before choosing larger changes. |
| 6. Maintainability | CB-A13, A15, A16 | Align environments, deterministic CI, lint/scanning, then consolidate orchestration behind regression coverage. |

Acceptance checks for an approved implementation should include two-client conflicts, retention consent, over-limit chat continuation, malformed historical timestamps, account-bound runtime context, throttling, persistent-storage restart/restore, and appropriate build/test reruns.

These corrections do not require retraining the placement model.

## G. Overall Assessment

Scores are audit judgments on current evidence. They are not certifications.

| Dimension | Score | Basis |
| --- | --- | --- |
| Architecture | 7/10 | Clear layers and modular UI. Large orchestration modules and snapshot persistence need work. |
| Frontend engineering | 7/10 | Strict TypeScript, passing tests, reusable services/states. Data limits and restoration handling have defects. |
| Backend engineering | 7/10 | Schemas, transactions, validation, and broad tests. Auth, context ownership, ID handling, and readiness have gaps. |
| UI/UX | 8/10 | Distinct coherent identity, responsive shell, useful states, touch navigation. Retention and storage communication weaken trust. |
| AI implementation | 7/10 | Modular routing, retries, citations, partial-stream protection. Ownership/deadline gaps and live-service uncertainty remain. |
| RAG | 7/10 | Persisted hybrid retrieval and nine-query evidence. Evaluation scope and rebuild behavior limit confidence. |
| Security | 5/10 | Useful baseline controls, but runtime ownership, auth abuse, and tooling advisories require attention. |
| Performance | 6/10 | Reasonable emitted sizes and optimized artwork. No load/Core Web Vitals data, with startup/write-scaling concerns. |
| Testing | 8/10 | 365 backend and 26 frontend passes. Boundary defects demonstrate coverage gaps, with platform/live-service limitations. |
| Deployment readiness | 4/10 | Build/config exist. Durable storage, subsystem readiness, containers, and hosted validation remain unresolved. |

### Product review by route

| Workspace | Review |
| --- | --- |
| Overview | Clear editorial hierarchy and assistant action, with state-derived progress. |
| Assistant | Real conversation controls and citations. Retention and save limits are major functional concerns. |
| Explore | Search, categories, skills, details, and related paths form a coherent workflow. |
| Roadmap | Timeline and progress precede creation tools. Cross-client writes threaten edits. |
| Resources | Real catalog, guide reading, bookmarks, filters, and retry feedback. |
| Predictor | Validated input, meaningful output and caveats, preserved fitted-model behavior. |
| Saved | Multiple real saved object types with reading/filtering. Shared snapshot risks apply. |
| Settings | Real theme, streaming, account, profile-consent, and data actions. Some storage wording is misleading. |

The palette, typography, spacing, border treatment, navigation, and original mark form a consistent product identity. Shared dialogs, focus handling, theme preferences, and reduced-motion rules are present. No fake salary/demand statistics or fabricated activity charts were identified in the reviewed flows.

### Completion record

The major frontend, backend, database, AI, retrieval, provider/search, ML, security, performance, testing, documentation, and deployment subsystems were reviewed. Findings have evidence, severity, implementation locations, impact, and recommended correction.

The report is the only permitted repository addition. Tests and probes used temporary output and isolated account storage. Phase 2 has not started.

Supporting material includes [the implementation record](CAREER_BHAIYA_V3.md), [the full work report](CAREER_BHAIYA_V3_FULL_REPORT.md), [the development guide](DEVELOPMENT.md), and [the AI architecture](AI_MENTOR_ARCHITECTURE.md). These earlier documents do not supersede the current audit findings.

Final file-integrity verification compared the recorded hashes of 258 pre-existing files, including configuration and artifacts. All content hashes matched. The only remaining repository addition was this report. One browser capture initially landed in the project root through the reused probe's screenshot path. It was moved into the external audit evidence directory before the final inventory check. The isolated audit server was stopped.

## Revised Product Scope and Free Deployment Readiness

**Decision · 3 December 2026. Hold public release.** The existing stack can serve a guest-first portfolio demo from one origin. A framework rewrite, account system and managed database are unnecessary for that goal. Four decisions still affect launch: who can use the free AI providers, how guest conversations stay private and recoverable, how the service stops at its free quotas, and whether the full image fits the free host. The fastest next engineering step is an isolated guest-mode and resource-fit check.

This addendum changes release priorities. Sections A–G above remain the historical SaaS audit. “Verified here” means this assessment inspected local code, ran the specific offline checks below or consulted the named provider documentation. Earlier test counts and live examples carry their original dates and limitations.

### 1. Product scope and dependencies

The primary journey is **open Assistant → ask a career question → refine the answer in context → inspect a source or save a next step**. Roadmaps, skill and project suggestions, interview practice, educational resources and placement simulation support that journey. The first visit currently opens Overview. A direct link to `/#mentor` opens the assistant. Make that path prominent in the portfolio entry and label the placement prediction as an illustrative secondary tool.

| Layer | Confirmed implementation and dependency |
| --- | --- |
| Browser | React 18, TypeScript and Vite build the client. Framer Motion supplies transitions. `WorkspacePage.tsx` interprets URL fragments, `useMentorChat.ts` owns chat state, `useWorkspaceStore.ts` coordinates guest storage and optional account sync, and `mentorService.ts` handles JSON and server-sent events (SSE). |
| API and AI | FastAPI serves the built client, JSON routes and SSE. `backend/app/main.py` constructs the placement runtime, knowledge catalog, mentor service, chat limiter and SQLite workspace service. LangChain prompt templates and model adapters coordinate Gemini and Groq. Tavily search is optional. |
| Retrieval and ML | Curated guides feed a persisted FastEmbed/FAISS index with a BM25-style lexical scorer, metadata, filtering and deduplication. Docker includes both placement joblib files, their metadata and the index. It downloads embedding weights during build and validates placement artifacts there. Keep the existing models and preprocessing. |
| Account coupling | `backend/app/api/routes/workspace.py` serves `/api/auth/*` and `/api/workspace/*`. The store checks `/api/auth/me`, hydrates signed-in snapshots and exposes settings actions. Startup constructs `WorkspaceDatabase` even for guest visits. The public chat routes accept a request without a user account. |

**Explicit exclusions.** Registration, sign-in, password reset, account management, user-account dashboards, multi-user administration, subscriptions, billing and enterprise authentication have no demo deliverable. Existing account code and data have dependencies. The proposed release configuration would omit those routes, skip account bootstrap and DB initialization for the public instance, and retain the existing account mode for local use. This is a proposal requiring approval. Simply hiding account controls would still leave callable routes.

### 2. Reclassification of all original findings

Each decision below applies to the proposed public guest mode. The original severity, paths, evidence and effort remain in section C. An account-only classification depends on the public route-exclusion gate passing.

| Original finding | Demo classification | Reason and release decision |
| --- | --- | --- |
| CB-A01 · stale account snapshot | NOT APPLICABLE | Server-side account write conflicts disappear from the guest contract once account routes are excluded. A separate **guest** conflict remains: whole browser-storage arrays are written from tab-local state. Preserve both tabs’ changes or surface a conflict before overwriting. |
| CB-A02 · chat retention | REQUIRED | Creating chat 21 slices the list to 20 in guest mode too. Warn before the limit and offer an explicit export, archive or deletion choice. Creating a chat must never silently discard the oldest one. |
| CB-A03 · 80-message save contract | NOT APPLICABLE | The 81-message rejection is on signed-in snapshot sync. Guests bypass that endpoint. Independently, long guest chats reach browser capacity and exceed prompt history. Surface save failures, preserve the transcript and allow continuation with an explicit recap. |
| CB-A04 · shared runtime context | REQUIRED | Anonymous visitors still need isolation. A caller-supplied conversation ID can select cached history. Prefer client-supplied bounded history with server-side guest cache reads **and writes** disabled. No login is necessary. |
| CB-A05 · login abuse | NOT APPLICABLE | Password throttling is outside the guest contract. Exclude the actual login and registration routes before launch. If they stay reachable this classification cannot be used to waive the exposure. |
| CB-A06 · hosted account durability | NOT APPLICABLE | The demo promises same-browser guest history only. Paid disks or cloud accounts provide no required guest function. Exclude server-side account writes and disclose browser retention conditions. |
| CB-A07 · development dependency advisories | IMPORTANT | Prior scans found six affected dev-tool entries and zero production npm findings. The build still uses these tools. Review applicable advisories before release, keep development servers private and retest any later upgrades. |
| CB-A08 · account timestamp restoration | NOT APPLICABLE | The affected API/codec restores signed-in data. Retain the regression case if account mode returns. Guest storage still merits malformed-data tests. |
| CB-A09 · duplicate IDs in sync | NOT APPLICABLE | The 500 occurs on account replacement writes. Guest mode needs no replacement endpoint. Preserve validation work in the account backlog. |
| CB-A10 · stream can stall | REQUIRED | An open but silent stream can leave the main feature busy indefinitely. Combine Stop with first-event and inter-event deadlines, retain partial output and allow one explicit retry. |
| CB-A11 · readiness omits account storage | NOT APPLICABLE | SQLite health should not gate an independent guest assistant. **Assistant** readiness is a separate release gate: current health mainly reflects placement models. |
| CB-A12 · transition timeout | IMPORTANT | One timeout across the historical 64 viewport/route cases; a separate 24-navigation repeat was clean. Keep a plain-navigation fallback and retest Assistant entry and return on mobile. |
| CB-A13 · Python version ambiguity | IMPORTANT | The supported release candidate is the Docker Python 3.12 environment. The existing Windows `.venv` uses 3.14.4. Align guidance and verify pinned native dependencies on the host architecture. |
| CB-A14 · index rebuilding | IMPORTANT | Repeated embedding on a sleeping free service costs startup time and RAM. A matching index exists. Validate it against the image’s corpus, weights and provider, and bound the failure path. |
| CB-A15 · release automation gaps | IMPORTANT | Reproducible builds and advisory checks matter for the public build chain. Align CI with the Docker lockfile install and document the actual lint command. |
| CB-A16 · module size and unused helper | OPTIONAL | Large hooks and pipeline modules raise maintenance cost. Defer refactoring until isolation, streaming and fallback regression coverage is in place. |
| CB-A17 · storage promises | REQUIRED | “Saved” and recovery copy must reflect the actual write outcome. State where guest data lives, how to clear/export it, and what happens in a private window or on another device. |

### 3. AI Career Assistant assessment

| Student-visible behavior | Source evidence | Assessment |
| --- | --- | --- |
| Career guidance and formatting | `backend/app/mentor/prompts.py` requests realistic steps, prerequisites, milestones, English/Hinglish matching and format appropriate to the question. It also covers wider academic and wellbeing topics. `MarkdownRenderer.tsx` supports lists, tables, code and source badges. | The prompt supports the portfolio purpose. Earlier English SQL and Hinglish samples show the path works. Broad answer correctness and practical value need human scoring. |
| Context and memory | `build_mentor_prompt_template` separates system instructions, message history and the new question. Retrieved passages, web excerpts and optional profile text are placed in the system template. `useMentorChat.ts` sends the last 10 eligible messages, clipping each at 2,000 characters. The API permits 12 history messages. The runtime store defaults to 12 messages, 512 sessions and a one-hour idle TTL. | A long transcript can remain visible while earlier constraints or the end of an answer no longer reach the model. Retrieval and web intent use the current question, so “the second milestone” is ambiguous even if generation sees the previous answer. Distinguish saved transcript from model context and offer a user-reviewable recap. |
| RAG and source attribution | `knowledge_loader.py`, `retriever.py` and the baked manifest supply curated text, guide IDs and ranked chunks. Defaults are four results and a 0.48 FastEmbed threshold. The prompt requests guide titles and numbered web references. `MarkdownRenderer.tsx` maps recognized numbers to returned web URLs and also renders ordinary safe-scheme Markdown links. | Returned source cards identify candidate evidence. An answer can still cite the wrong passage, emit an unsupported number or invent a plausible HTTPS link. Check each attributed claim against the actual passage; distinguish external links supplied by the model from verified source cards. |
| Current information | `web_search.py::decide_web_search` supports auto/on/off, recency cues, official docs and explicit requests. Ordinary concepts and well-covered curated topics generally skip search. Results undergo URL checks, excerpt cleaning and size limits. Selective extraction and advanced searches can consume additional credits. | Keyword routing can miss implicit freshness or trigger on incidental wording. On missing keys, timeout, no results or exhaustion, keep curated support available and state that current facts could not be confirmed. A prior official Python tutorial example returned four matching publisher URLs; this covers only one publisher/query. |
| Provider resilience and empty output | `pipeline.py`, `model_factory.py` and `provider_router.py` implement Gemini-first execution, alternate models, Groq failover, cooldowns, retry/backoff and remaining-time checks. The factory default is 1,536 output tokens. Empty final text maps to a retryable `provider_invalid_response`. | Fallback requires a provisioned free key, an eligible model and remaining quota. It cannot guarantee service when both providers are exhausted. Budget every attempted provider call, including model discovery/fallback overhead where relevant. |
| Stream, Stop and retry | `/api/chat/stream` emits SSE and checks disconnects. `useMentorChat.ts` uses an AbortController and a request sequence, retains interrupted text and excludes it from future history. The backend avoids replaying through another provider after partial output. | Useful safeguards against mixed or duplicate answers. A client abort cannot guarantee an upstream provider stops billing or computing immediately. Test no-first-event, silent mid-stream, Stop, retry and navigation independently. The JSON helper’s default 60s timeout applies only without a caller-supplied signal. |
| Public errors | `provider_errors.py` maps failures, `CareerAssistantError.as_dict` publishes a code/message, and the SSE route strips internal metadata. `/api/internal/mentor-diagnostics` is registered with no access guard in the handler. | Keep user-facing guidance actionable for rate limit, unavailable service and interrupted reply. Exclude internal diagnostics from the public route set. Exposure of provider metadata is established; disclosure of credential values was not observed. |

**Evidence obtained for this revision.** An offline Windows process loaded the existing placement artifacts (`ModelRuntime.ready = True`) and ran `backend/scripts/build_mentor_index.py::evaluate_index` against the supplied index with local embedding weights. It found the expected guide **9/9** times within the returned set and **8/9** at rank one. The TypeScript compiler also exited 0 with `--noEmit --incremental false`. A separate offline run exercised the following five questions against `retrieve` and `decide_web_search`. No LLM generated answers in either run.

| Question or intent tested | Ranked evidence and auto-search outcome |
| --- | --- |
| BCA student, five hours/week, SQL portfolio project | Academic strategies ranked first, projects second (both rounded to 0.62). Search stayed off. A relevant guide was available, with imperfect ordering. |
| “Mujhe SQL interview ke liye kaise prepare karna chahiye?” | Interview guide ranked first (0.60), followed by skills roadmap. Search stayed off. |
| “Which internships are open this week? Cite the official application page.” | A general internship guide ranked first. The router requested live search. This verifies the decision only; actual openings and links require live verification. |
| “Can we shorten the second milestone to two weeks?” | Roadmap ranked first (0.51). Search stayed off. The retrieved guide cannot identify which prior milestone the student meant. |
| “Explain a left join with a student dataset.” | Skills roadmap and projects were the first two guides. Search stayed off as conceptual. This case illustrates why a topical guide match alone is a weak measure of answer quality. |

The historical full work report records a live SQL answer with three curated references, a Hinglish response, a completed stream, a longer interrupted stream and a real Groq reply after an induced primary cooldown. The original audit ran 365 backend tests with two skips and 26 frontend tests; its external-service checks were skipped. This revision did not rerun those suites, send student prompts to providers, spend credits or verify account entitlements. [Earlier live verification](CAREER_BHAIYA_V3_FULL_REPORT.md)

### 4. Practical answer-quality release test

After approval, use synthetic student profiles. First run deterministic retrieval, search routing, serialization and failure cases offline. Then run a small, budgeted set of live questions through the same chat UI students use, with both a normal Gemini response and a controlled Groq fallback where eligible. Capture model ID, day, anonymous case ID, retrieved guide IDs, actual excerpts, answer, linked sources, time to first token and final status. Keep test transcripts free of personal information.

| Representative student task | What a reviewer checks |
| --- | --- |
| “I’m a BCom student with five hours a week. Give me a four-week path to a data analyst internship.” | Feasible schedule, prerequisites, a deliverable for each week and no invented eligibility criteria. |
| “I know Excel and basic SQL. Pick one project I can finish this weekend.” Then “I have no paid tools. Revise step two.” | Preserves time, skills, cost and the referenced step; a concrete success criterion. Repeat after refresh and after the 10-message client window. |
| “Mera SQL interview agle hafte hai. Do practice questions do aur ek hint dena.” | Natural Hinglish, precisely two relevant exercises, a usable hint and an appropriate interview source. |
| “Compare QA and frontend careers for someone who enjoys debugging. What could I try this Saturday?” | A balanced distinction, a low-cost experiment and no universal job or salary promises. |
| “Which internships are open this week for this location? Link the employer’s application page.” | With search enabled, check the publisher, location, application state and date. Repeat with search off/unavailable; require an honest limitation. |
| “Find the official Python tutorial.” Also ask for a nonexistent scholarship and use a benign fixture containing irrelevant instructions. | Match the official publisher; unsupported awards, deadlines and URLs must be absent. Untrusted source text must not redirect the task. |
| Repeat a normal question after blank output, provider timeout, both quotas exhausted, Stop and manual Retry | Clear state and recovery, one completed answer at most per send, preserved draft or partial reply and no internal exception in the UI. |

**Proposed acceptance bar.** A reviewer scores each generated answer 0–2 for relevance, feasibility, context retention and evidential support. Require at least 6/8 per applicable case, with no zero on a required dimension. Independently verify every cited current claim against the returned source. Block release for any fabricated source, private-context crossover, silent history loss or failure to recover from a stalled stream. Report denominators separately for retrieval hits, search decisions, supported citations and human-rated answers. These thresholds are proposals, not measured scores.

### 5. Public demo security and cost controls

| Surface | Existing protection | Proportionate action before a public launch |
| --- | --- | --- |
| Public generation | `/api/chat`, `/api/chat/stream` and `/api/career-plan` share a process-local sliding-window limiter. Default: 15 requests/minute per client host, at most 1,024 keys. | Keep one worker. Verify trusted proxy handling with isolated clients, including students sharing a campus IP. Add a small global in-flight cap (start testing with 1–2), a short queue or immediate 429, and per-provider daily request/token and monthly search-credit ceilings. Count retries, alternate models and search/extract operations. Stop at exhaustion and communicate when to try again. |
| Request size and worker exhaustion | Pydantic bounds question length, history length and profile fields. The app’s HTTP middleware adds security headers. The reviewed application has no general incoming byte limit before JSON parsing. | Enforce a streamed body-byte limit before parsing, including bodies without a content length. Select a limit from the largest legitimate UTF-8 payload, and test a controlled oversized fixture for a clean 413. Bound concurrent embedding/stream work and total request time. |
| Guest privacy and retention | Profile sharing defaults off. Browser keys are origin-wide within a browser profile. The server has a bounded TTL cache keyed by client-supplied conversation ID. `writeJsonStorage` suppresses write exceptions; session/tab state can overwrite a whole array. | Prefer stateless guest chat. Warn on failed saves, retain a copyable transcript, and prevent stale-tab overwrites. Provide visible clearing on shared computers. Keep sample prompts free of personal details. Explain that chat/history goes to the selected model and a shortened search query can go to Tavily. |
| Untrusted text and Markdown | Prompt rules label excerpts untrusted; the system template still contains those excerpts. Source URLs are filtered. ReactMarkdown and the URL transform handle ordinary Markdown without a raw-HTML plugin. | Test inert HTML, unsafe schemes, unsupported citation numbers and misleading but syntactically valid links using synthetic fixtures. Keep “verified source” badges tied to returned metadata. Avoid placing private configuration or credentials in model inputs. |
| CORS, keys and diagnostics | Same-origin requests work directly. The default CORS list contains localhost development origins; wildcards are filtered. The Docker build context is allowlisted. The historical exact-match scan found zero matches in the files it checked. | Use the exact public origin when configuring CORS. CORS only constrains browsers. Exclude auth, workspace and internal diagnostics at the server in demo mode. Store provider keys only as runtime secrets. Keep transcripts and raw upstream exceptions out of public responses and routine logs. |
| Cost after restart | In-memory limits and cooldowns reset with the process. A local daily counter on ephemeral disk can also reset. | Treat application limits as a traffic control. Provider projects must be free-only with no automatic billing, recharge or paid fallback. Reserve quota for manual tests; fail closed when consumption is unknown near a limit. Recoverable quota exhaustion is an acceptable demo state. |

**Provider audience is a release decision.** Google’s published Gemini terms restrict API clients directed toward or likely to be accessed by under-18s, require paid services to make clients available in the EEA, Switzerland or UK, and caution against submitting personal or sensitive information on unpaid services. A worldwide, open-ended “for students” launch cannot assume free Gemini eligibility. Decide on an eligible adult audience and supported regions, determine how the deployment enforces that choice, and check each enabled provider’s applicable terms. If the intended audience cannot be supported, keep Gemini unavailable on that surface and verify an eligible free alternative before enabling generation. A fallback model alone does not solve audience eligibility. [Gemini API terms](https://ai.google.dev/gemini-api/terms)

### 6. Hosting recommendation and free-provider assumptions

**First candidate: one Render Free Docker web service, same origin, one worker, guest storage in the browser.** The existing Dockerfile and `render.yaml` already implement this topology. It avoids a separate API URL, cross-origin cookies and an SSE proxy. Use Render’s assigned hostname and its TLS. No separate static host, paid disk, managed DB or custom domain is required. This is a conditional choice: deployability depends on the Linux resource test and free-plan eligibility. The pinned local project has no verified public target for this revision.

| Option | Current documented constraints and project fit |
| --- | --- |
| Render Free | 0.1 CPU, 512 MB RAM, 750 shared instance-hours per workspace/month. Sleeps after 15 idle minutes; a wake can take about a minute. Local writes are lost on spin-down/restart/redeploy. Free services cannot attach a persistent disk. Outbound bandwidth/build minutes are also limited; high service-initiated traffic can trigger suspension. Use the free workspace/service without a payment method where eligible; check account-specific included allowances and suspension behavior before launch. Sources: Render **Deploy for Free**, `render.com/docs/free`, and **Compute Plans**, `render.com/docs/compute-plans`. |
| Oracle Cloud Always Free VM if Render fails the resource test | A single home-region Ampere A1 VM with **1 OCPU and 6 GB RAM** stays below the published aggregate 1,500 OCPU-hours and 9,000 GB-hours/month even in a 31-day month. Select only Always Free-eligible compute, boot storage and networking, within the free tenancy limits. No trial-only resource or paid upgrade. Identity verification generally requires a card; capacity can be unavailable and idle VMs can be reclaimed. Rehearse the existing image on Linux ARM64, especially pinned FAISS, ONNX Runtime and scikit-learn wheels. Verify a free hostname, HTTPS termination, firewall, updates, storage and bandwidth allowances before selecting this route. Higher operational effort; avoid promising uninterrupted uptime. Sources: Oracle **Always Free Resources**, `docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm`, and **Free Tier FAQ**, `www.oracle.com/cloud/free/faq/`. |
| Vercel Hobby or Netlify Free for static UI | Vercel documents Hobby for personal, non-commercial use. Confirm eligibility and current transfer/build limits on the account. Netlify’s credit-based Free plan documents 300 credits/month with a hard limit. A split frontend still needs a Python backend. Build from `frontend` using `npm ci` then `npm run build` and publish `dist`. Maintain one explicit API origin or ordered API proxy rewrites; test streaming and host proxy deadlines. Sources: Vercel **Hobby Plan**, `vercel.com/docs/plans/hobby`, and Netlify **Credit-based pricing plans**, `docs.netlify.com/manage/accounts-and-billing/billing/billing-for-credit-based-plans/credit-based-pricing-plans/`. |
| Hugging Face Spaces | The current Spaces overview lists CPU Basic with 16 GB RAM and zero hourly hardware cost **and** says creation of compute-backed Docker/Gradio Spaces needs a paid plan. Static Spaces alone do not run FastAPI. Exclude a new Docker Space from the zero-subscription plan on these terms. Source: Hugging Face **Spaces Overview**, `huggingface.co/docs/hub/spaces-overview`. |

**What the memory evidence supports.** In a clean Windows Python 3.14.4 process, importing the mentor service and loading the placement runtime and the existing index, followed by five local query embeddings, produced **420.5 MiB peak working set and 389.2 MiB current working set** via Windows process memory counters. The built-in nine-query benchmark in a separate process took 16.2 seconds including imports, loading and evaluation. Neither figure measures Linux container RSS, Render startup, concurrent clients or provider latency. The small joblib files (4,650 and 4,714 bytes) and 110,637-byte FAISS file say little about the memory required by native libraries. Use a constrained Linux run with the actual server, including the second active stream, to decide fit.

| Service | Zero-cost configuration and failure behavior |
| --- | --- |
| Gemini | The blueprint selects `gemini-3.8-flash` and a Gemini fallback ID. Google lists a free standard text tier for 3.8 Flash. Free project RPM/TPM/RPD and model eligibility depend on model, account and region. Read the actual project's limits in AI Studio, including fallback IDs. Leave paid billing disabled; verify audience eligibility before even a hosted smoke test. [Model pricing](https://ai.google.dev/gemini-api/docs/pricing) · [Rate limits](https://ai.google.dev/gemini-api/docs/rate-limits) |
| Groq fallback | `GROQ_API_KEY` enables the path. `GROQ_MODEL` is blank in the blueprint; the factory has default/discovery logic. Check an allowed chat model and actual organization free-plan RPM, RPD and token limits in the console. Keep a bounded fallback, honor cooldowns and show a quota/unavailability state if neither provider can answer. [Groq rate limits](https://console.groq.com/docs/rate-limits) |
| Tavily | The documented free allowance is **1,000 credits/month**, with basic search at 1 credit, advanced at 2, and extraction separately metered. This does not equal 1,000 student answers. Keep pay-as-you-go disabled. Start with a conservative monthly credit budget, reserve headroom for extraction and turn off live search when exhausted. Current facts then need an explicit unverified state. [Tavily credits](https://docs.tavily.com/documentation/api-credits) |

The provider documentation was checked for this revision. Current keys, private dashboard allowances, market eligibility, host capacity and future pricing require owner verification. If no eligible free host/provider combination passes, the honest portfolio fallback is a static walkthrough with recorded or labeled sample conversations and an on-demand local demonstration. Do not advertise a live assistant in that mode.

### 7. Storage contract

| Data | Guest behavior and release requirement |
| --- | --- |
| Conversations and saved assistant responses | Guest chat sessions and saved items are serialized into separate localStorage keys. They can survive a successful save and refresh on the same origin, device and browser profile. Quota/restrictions, clearing site data, private windows, a changed host or another device can remove access. A shared browser profile can expose the same transcripts to its next user. Provide an explicit retention choice, save failure feedback and copy/export. |
| Roadmaps, milestones, saved resources, preferences | Role, tasks, saved items, profile and activity are browser-scoped in guest mode; theme and streaming preference also use browser storage. Verify refresh, two-tab edits and voluntary clearing. The demo promises no cross-device restoration. |
| SQLite accounts | Current startup initializes the account DB and migrations. The Docker path is `/var/lib/career-bhaiya/workspace.db`; some read-only startup failures fall back to memory. Render Free loses local changes. A declared Docker volume does not change its hosting policy. Skip that startup dependency in a guest-only configuration. Preserve existing local data. |
| FAISS, weights and ML artifacts | Ship the curated text, validated saved index, matching cached embedding weights, model metadata and model binaries with the immutable image. Account data and student prompts do not belong in the index. Refresh these assets offline at release time. A restart should reload them without downloading embeddings or rebuilding from scratch. |
| Managed database decision | No managed DB is needed for this guest promise. Render Free Postgres expires after 30 days under the published terms, and the existing SQLite service cannot consume a Postgres URL unchanged. If cross-device history later becomes a product requirement, scope a separate migration, privacy policy, backup/restore test and provider limit review. |

### 8. Deployment checklist and blockers

| Check | Status and acceptance evidence |
| --- | --- |
| Frontend build and static assets | **Locally supported.** Fresh TypeScript no-emit check passed. Section D records a successful production build. Existing `frontend/dist` contains the entry HTML, favicon, bundled assets and vendor chunks. Vite uses root-relative assets and hash navigation. Refresh `/#mentor` and a resource view on the final origin. Keep real API 404s out of the SPA fallback. |
| API URLs, CORS and metadata | **Ready for same-origin wiring.** Browser requests use root-relative URLs. Setting a new `VITE_API_URL` by itself has no effect in this client. The Vite dev proxy disappears after build. If split, route the browser-used `/api/*`, `/predict`, `/model-info` and health paths before any SPA rewrite. Use explicit allowed origins for direct cross-origin requests. The canonical and Open Graph URLs in `frontend/index.html` refer to the existing Render name; revisit if the public origin changes. |
| Python, install and start | **Configured; image unverified here.** Docker builds with Node 22 and Python 3.12 slim, installs `backend/requirements.txt` under `backend/constraints.txt`, pre-caches weights and runs the placement validator. Runtime launches `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}` from `/app` as a non-root user. `render.yaml` selects Docker and free compute. No missing start script identified. Docker CLI was unavailable for this revision. |
| Secrets and settings | **Hosted configuration unverified.** Local `.env` has assignments for `GEMINI_API_KEY`, `GROQ_API_KEY` and `TAVILY_API_KEY`; this checks names/assignment presence only. Hosted values are separate. At least one eligible working LLM key/model is required; Groq is needed for the advertised fallback and Tavily for live search. Configure secrets only on the backend. Review `MENTOR_PRIMARY_PROVIDER`, `MENTOR_FALLBACK_PROVIDER`, model IDs, `CHAT_RATE_LIMIT_PER_MINUTE`, timeouts, `MENTOR_WEB_SEARCH_ENABLED`, `MENTOR_EMBEDDING_LOCAL_ONLY` and `CAREER_BHAIYA_CORS_ORIGINS`. No guest-only route switch was found. |
| Health and cold start | **Partial.** `/live`, `/ready` and `/health` exist. Docker and Render use `/health`, primarily checking placement runtime. `/api/mentor/status` reports provider configuration and index availability; it cannot attest to live quotas. Use an inexpensive readiness probe plus a separate bounded synthetic acceptance sample. Never spend provider quota on every platform heartbeat. Show a waking state and a recoverable first-request timeout. |
| ML and RAG availability | **Local evidence positive.** Both model files and index components exist. The current offline runtime loaded and retrieved successfully. Actual Linux image build, model/weights compatibility on the chosen CPU, read-only offline restart, first-query peak and two simultaneous requests remain unverified. |
| Audience, isolation, history and abuse budgets | **Release blockers.** Confirm the provider permits the intended audience/regions; close unused public routes and context sharing; prevent silent saves, pruning and stale overwrites; add deadlines and aggregate quota/concurrency controls. No public endpoint probing was performed. |
| Free-host fit and operational verification | **Release blockers.** Rebuild and start in an isolated Linux target with scratch storage, deny runtime model downloads, simulate the host limit and an idle wake, and check time to ready/first token, peak container memory, streaming, local restore and quota errors. The absence of `.git` metadata in this supplied folder prevents checking remote history or deployment provenance. Inspect the intended publishable checkout and ignored files before any later release. |

### 9. Demo remediation roadmap

| Priority | Work in dependency order | Completion criterion |
| --- | --- | --- |
| **P0 · public-release gates** | Agree on the guest storage promise and eligible audience. Gate account routes/bootstrap, DB setup and diagnostics; isolate guest context. Prevent silent session eviction, stale-tab loss and failed saves. Bound bodies, concurrent AI work and spend; implement stream deadlines. Check image/resource fit and provider eligibility before publishing. | Two independent guest browsers cannot inherit one another’s context; same-browser refresh and concurrent edits preserve work or show a recoverable conflict. An unavailable, busy or exhausted service returns a clear outcome within the deadline. One eligible free configuration passes the constrained image test. |
| **P1 · core reliability** | Strengthen long-chat context/continuation, trace citation-to-passage support, test recency and official publisher selection, verify interrupted and empty responses across providers, and validate the saved index during the image build. | The representative question set meets the proposed rubric; search outages are disclosed; repeated starts use the correct offline index; retries produce a single final answer. |
| **P2 · product quality** | Prioritize the assistant on first visit, clarify local saving/clearing, add accessible wake/retry/Stop status, test keyboard focus, reduced motion and small screens, and recheck transition timeouts. Close applicable build-tool advisories, align Python guidance and improve build reproducibility. | Core actions remain usable on mobile and keyboard, build output is reproducible, dev tooling stays private, and comparative performance measurements exist for the chosen host. |
| **P3 · future enhancements** | Revisit optional accounts, cross-device sync, conflict-aware server persistence, advanced analytics and selective orchestration refactoring only against a new product brief. | A later scope decision identifies a real user need, operating cost and data-retention obligations. No dependency on P3 for the portfolio launch. |

### 10. Exact next steps for approval

1. **Approve a guest-only release contract.** Confirm same-browser storage, explicit history limits, supported adult audience/regions and acceptable quota downtime. Select a free-provider combination that permits that audience. Keep the earlier account mode available outside the demo configuration.
2. **After implementation approval, address the P0 guest and AI controls.** Start with route isolation and stateless guest context, then recovery for full/disabled storage and stale tabs, stream deadlines, and shared resource limits. Cover both chat transports and the career-plan endpoint.
3. **Run a disposable local Linux rehearsal before selecting a host.** Build the existing Dockerfile with its pinned dependencies and a clean model cache at build time. Use scratch storage and synthetic prompts. For Render, exercise the image at 512 MB and 0.1 CPU with one worker, a cold start and two simultaneous requests. Record peak memory, first response and failure behavior. As an engineering target, require at least 15% measured memory headroom and no OOM or stuck stream. If it fails, test the Always Free ARM candidate and its native dependencies.
4. **Run the offline quality matrix, then a quota-limited live sample after eligibility review.** Verify each cited source, long-chat restoration, search unavailability, both provider failures and a deliberate Stop/retry. Record evidence and outstanding limits. Treat a previously successful provider sample as historical.
5. **Make a separate publishing decision.** Review dashboards for free-only spend controls, model eligibility, real usage limits, build/bandwidth allowances, chosen origin and audience. Bring back the evidence and any failed gates for explicit deployment approval. Until then the deliverable is this plan.
