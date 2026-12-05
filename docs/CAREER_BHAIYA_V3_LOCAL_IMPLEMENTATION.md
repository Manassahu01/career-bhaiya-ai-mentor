# Career Bhaiya V3 · Local implementation and verification

5 December 2026 · Windows · guest workspace

## Decision

**Ready for local guest use with the limitations below.** The guest app runs without SQLite. Overview, Assistant, Explore, Roadmap, Resources, Predictor, Saved and Settings remain available. Login and Register are visible in Settings, disabled and described by a shared **Coming Soon** label. No account features or hosting work were introduced.

The [original audit](CAREER_BHAIYA_V3_AUDIT.md) remains a historical snapshot. This report covers the implementation and its continuation, including changes that already existed when the work started. Git metadata was absent. The source checkpoint is at `%TEMP%\cb-guest-1204\backup`. Before resuming, a SHA-256 comparison against 254 baseline files found 35 modified, one added and none removed. The backup is separate from the working tree and should be copied somewhere durable if needed.

## Audit decisions

Verification here refers to the **local guest** scope. No finding about a signed-in or deployed system is certified by these tests.

| Finding | Local status | Change or evidence |
|---|---|---|
| CB-A01 · Stale snapshots | Fixed and verified | Guest writes compare the last serialized value inside an origin-wide lock. Storage events flag external changes. Conflicting drafts remain exportable. Account concurrency is deferred. |
| CB-A02 · Pruning | Fixed and verified | The checkout already kept more than 20 chats. Verified 23 in Edge and 25 in unit tests. Export, confirmed deletion, clearing, repair and storage warnings protect the retained transcript. |
| CB-A03 · Long conversations | Fixed and verified | Guest history bypasses the account limit. The browser retained 112 messages and sent 11 history entries. Earlier excerpts and selected numbered steps supplement recent turns. Regeneration retains the original exchange until success. |
| CB-A04 · Unowned history | Fixed and verified | The pipeline neither resolves nor appends cached chat history. Normal and streaming requests ignore IDs. Career plans reject IDs and use explicit plan inputs. Tests inspect provider inputs and a seeded store. |
| CB-A05 · Account abuse controls | Not applicable | Normal server has no auth routes. No login requests observed. No new authentication or password controls. Public generation limits are separate. |
| CB-A06 · Hosted account persistence | Deferred with reason | Hosting and accounts excluded. Optional legacy modules and migrations remain. Tests use disposable SQLite files. |
| CB-A07 · npm advisories | Already working and verified | The checkout already had the updated lockfile. Clean installation, both audits, tests and build succeeded. No dependency churn. |
| CB-A08 · Timestamps | Fixed and verified | UTC epoch milliseconds are bounded to 0 through 253402300799999. Browser restoration avoids invalid ISO conversion. Invalid chat records block automatic replacement of the original. |
| CB-A09 · Duplicate IDs | Fixed and verified | Duplicate messages within a chat, chat IDs, task IDs, resource IDs and insight IDs are checked before persistence. Browser hydration keeps readable records and offers recovery. |
| CB-A10 · Stream deadlines | Fixed and verified | Existing timers are configurable through the client. Cancellation, malformed frames, empty replies, disconnects, manual stop, partial text and replay are covered. |
| CB-A11 · Health reporting | Fixed and verified | Local health distinguishes process, provider configuration, index/backend, predictor and disabled account storage. A key does not establish entitlement. Hosted readiness is excluded. |
| CB-A12 · Navigation | Fixed and verified | Hash navigation applies immediately, independently of native View Transitions. Existing motion and reduced-motion behavior remain. Back and reload tested. |
| CB-A13 · Python | Fixed and verified | Local Python 3.12.10 matches the supported minor series and exact scikit-learn build. Ruff, constraints and instructions align with existing Python 3.12 CI. The original 3.14 environment was preserved. |
| CB-A14 · Embedding rebuilds | Fixed and verified | Compatible artifacts load read-only. Missing, stale or incompatible files use BM25. Tests prohibit runtime rebuilds and check altered passages, model, provider and dimensions. |
| CB-A15 · Reproducible checks | Fixed but not fully verified | Existing npm ci and Oxlint retained. CI now keys its cache to the lockfile, scans npm and Python, and builds a scratch index before checking the shipped one. Local checks ran. Hosted CI was not run. |
| CB-A16 · Orchestration | Fixed and verified | Removed account orchestration from guest hooks and unified context, source validation and replay. Kept the inline Markdown helper because a test calls it. Broad pipeline refactoring was deliberately deferred. |
| CB-A17 · Privacy wording | Fixed and verified | Settings, Assistant, API docs, environment template and local guide describe browser limits, sharing, export, provider calls and optional search. No claim of guaranteed backup. |

## What changed for students

- Chats, roadmap progress, saved items and profile stay in the current browser profile and origin. Settings never probes an account service. Theme changes propagate across tabs. The browser can still delete data or deny writes.
- Conflicts preserve the older tab for manual export. **Retry save** can recover from a temporary storage failure. With malformed history, export both the original bytes and readable chats before confirming **Repair**. History export is plain JSON. Import is unavailable.
- Clearing chats also removes mentor activity. Saved copies and exported files remain separate. On shared devices, close other tabs, clear the full workspace, check for write warnings and move any downloads somewhere private.
- The current question is capped at 2,000 characters. Up to ten recent complete turns and one short extract from earlier turns form the context. A reference to a numbered step can recover that passage from the middle of a long answer. This is selective quotation, so details can still be missed.
- Retry after reload works on the latest interrupted answer. An unsuccessful regeneration leaves the old prompt and answer accessible. Starting a new chat or clearing the active one is disabled during generation. Clearing a populated chat now requires confirmation.
- The latest answer owns the source drawer. Guide passages and web metadata remain separate. Saved replies retain source metadata. Unknown generated links are suppressed and remote Markdown images are blocked. Source matching cannot establish that a sentence is factually supported.
- The Assistant welcome screen opens at its heading on small screens. Notification semantics and destructive button contrast were corrected. The existing visual identity, navigation, themes and lazy Resources view remain.

## Local service boundaries

The normal FastAPI entry point always uses guest mode, even with an old mode setting. Legacy account clients and testable SQLite modules remain dormant. Career-plan, JSON chat and streaming share a per-client sliding window and admission controls. A caller-provided ID cannot retrieve a previous prompt. The planner consumes only its declared fields. The public response intentionally omits provider internals. Backend metadata identifies the actual provider.

Defaults are 15 requests per IP per minute, two generations in flight, 262,144 body bytes, 150 provider attempts and 24 search credits per day per process. The frontend stream allows 45 seconds for the first event, 30 seconds idle and 75 seconds overall. Server limits are 40, 25 and 65 seconds respectively. Provider failover stops after output starts. Rate limits are process-local. Vite clients share the proxy IP. Use loopback and disable trusted proxy headers.

The retriever checks the live corpus hash, chunk metadata and text, FAISS dimensions, model identity and index count. Query embeddings load lazily from cache. A failure disables vector search for that process and preserves lexical retrieval. Restart after fixing the cache. Both Logistic Regression pipelines remain read-only. Their probabilities describe synthetic data and must not be used for real placement decisions.

## Verification ledger

Results distinguish archived logs from new checks. Counts from focused and full runs overlap and should not be added together.

| Check | Outcome | Method and evidence |
|---|---|---|
| Historical audit | Reference only | 365 backend passes, two skips and 26 frontend passes reported by the audit. |
| Actual baseline | Mixed | Source-backup pytest had 370 passes, one Windows privilege skip and one unavailable Docker engine failure. Frontend baseline had 32 passes and a successful build. |
| Intermediate runs | Resolved regressions | Frontend runs had 30/32 and 29/32 passes during integration. Source-link fixtures, disclosure visibility and reader cancellation were corrected. Saved checkpoint had 38 frontend and 389 backend passes, one skip and one deselection. |
| Focused continuation | Passed | 41 backend tests for guest validation, provider routing and mentor endpoints. 18 frontend tests for chat flows and guest storage. |
| Full backend | 392 passed, one skipped, one deselected in 224.26 s | Python 3.12.10, offline model cache, pytest with only the container integration test excluded. Windows cannot perform the privilege-drop test. |
| Full frontend | 39 passed | Vitest, five test files. Node emitted experimental localStorage warnings in jsdom. Storage was also tested in Edge. |
| Build and lint | Passed | TypeScript no-emit, Oxlint, Vite production build, Ruff, Python compileall and pip check. No separate Python static type checker is configured. |
| Dependency verification | Passed | npm ci in a separate directory using the checked-in manifests. Full and production npm audits each reported zero. pip-audit 2.10.1 on the installed Python freeze reported no known vulnerabilities. |
| Browser matrix | Passed | Edge, eight routes × 360, 390, 430, 768, 1024, 1366, 1440 and 1920 px. No page errors, horizontal overflow or auth requests. All eight refreshed at 390 px. Both themes and reduced motion exercised. |
| Accessibility | Passed within tested scope | Axe WCAG A/AA scans of eight routes at 390 and 1440 px initially found an unsupported accessible label on a generic notification container and low danger-button contrast. The second run reported zero violations. Screenshots confirmed the mobile heading is visible. |
| Browser persistence | Passed | Two tabs, 23 conversations, blocked stale write, reload, JSON export of 23 and confirmed clear. Synthetic quota failure preserved the saved version and Retry save persisted the draft. |
| Browser chat and navigation | Passed | A 110-message fixture grew to 112 with only 11 history entries sent. Malformed SSE retained partial text. Retrying after refresh replaced it without duplicating the question. Overview → Assistant → Back worked with a throwing transition API. |
| Live normal chat and stream | Passed | Earlier synthetic SQL request through Vite returned HTTP 200, 172 characters and three guides. Gemini stream completed with four token events and no fallback. |
| Live fallback | Passed in isolation | Earlier process intentionally omitted Gemini. Groq returned 168 characters with fallback marked true. Quota, invalid key, overload and partial-output cases used mocks. |
| Live plan | Passed | Synthetic analyst profile through Vite returned HTTP 200, five tasks and three curated guides. |
| Live Tavily | Passed with a limitation | Official Python tutorial request returned HTTP 200, search status ok, three docs.python.org pages and four guides. No numeric inline citations appeared. Source metadata was available. Inline matching and failure cases were tested separately with controlled responses. |
| Shipped RAG index | Passed | Offline check-only evaluation loaded FAISS, 12 guides and 72 chunks. Expected source found for 13/13 cases and ranked first in 12/13. For the SQL/Python analyst interview question, the roles guide preceded the roadmap. |
| Placement | Passed | Artifact validation confirmed schema v1, full and early Logistic Regression, thresholds 0.5. Proxy and regression fixture returned 0.4618 full and 0.3066 early. Smoke checks included explanations, notices, readiness and structured 422 errors. |
| Report and release checks | Passed | Reran the 14 release-readiness tests after creating the report. All 14 passed in 5.88 seconds. The file list and all 17 finding IDs were checked against the checkout. |
| Optional Docker | Blocked | CLI present, Linux engine unavailable at baseline and on recheck. No changes to Docker, Render or deployments. |

The original nine retrieval questions still returned the expected guide in all nine, eight first. Four additional cases all ranked the expected guide first. This broadens coverage without demonstrating a semantic improvement on the original set. The main JavaScript bundle changed from 176.12 kB to 169.97 kB, or 53.10 to 51.95 kB gzip. These are build output sizes only. No startup, memory or throughput benchmark was run.

## Dependency review

The npm registry was queried for the affected historical versions. The two identifiers named by the audit were also checked against GitHub's advisory records. The ranges below describe the relevant version branches. No old tooling was installed.

| Package | Historical advisories and affected versions | Resolved checkout |
|---|---|---|
| Vitest | GHSA-5xrq-8626-4rwp below 3.2.6 and 4.0.0 to below 4.1.0. GHSA-82fw-gwwq-j7x9 from 2.1.0 to below 4.1.11. | 4.1.12 |
| Vitest mocker | GHSA-82fw-gwwq-j7x9 as above. GHSA-qxg6-89mg-rqv8 from 2.1.0-beta.7 to below 4.1.12. | 4.1.12 |
| tinypool | GHSA-5gmw-xhrv-c9v3 through 2.1.0. GHSA-85c8-ppgw-ccpr below 2.1.2. | Absent |
| esbuild | GHSA-67mh-4wv8-2f99 through 0.24.2. | 0.28.2 |
| Vite | Older branches through 6.4.1 for GHSA-4w7w-66w2-5vf9, through 6.4.2 for GHSA-v6wh-96g9-6wx3 and GHSA-fx2h-pf6j-xcff, through 6.4.3 for GHSA-9jrq-w75r-8gcw, GHSA-rq7h-c2jc-7f22, GHSA-698v-4r3x-3vcv, GHSA-r825-w8mm-5pxw and GHSA-587h-7wmj-h5pm. | 7.3.8 with React plugin 5.2.0 |
| vite-node | No direct row in the historical-version bulk response. | Absent |

These versions were already in the backup, including Oxlint 1.96.0. The local runtime was Node 26.12.1 with npm 11.20.0. CI targets Node 22. The clean install warned about deprecated whatwg-encoding and the esbuild installation script policy. Audits cover known advisories at the time of the scan. They cannot certify the supply chain. The pip-audit run used a pinned freeze without distribution hashes.

## Run locally in VS Code

Use the prepared environment. In the project root, open two PowerShell terminals.

**Terminal 1**

```powershell
.\.venv312\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --no-proxy-headers
```

**Terminal 2**

```powershell
npm.cmd run dev --prefix frontend -- --host 127.0.0.1 --strictPort
```

Open `http://127.0.0.1:5173/#mentor`. Use the same host and port on later visits. Check `http://127.0.0.1:5173/api/health` if a tool is unavailable. Press Ctrl+C in each terminal to stop. See [Development](DEVELOPMENT.md) for fresh setup, provider keys and cache recovery. The original `.venv` uses Python 3.14.4. Select `.venv312\Scripts\python.exe` in VS Code.

### Repeat local checks

```powershell
$py = ".\.venv312\Scripts\python.exe"
$env:PYTHONPATH = "backend"
$env:HF_HUB_OFFLINE = "1"
& $py -m pip check
& $py -m ruff check .
& $py -m app.ml.artifacts
& $py backend/scripts/build_mentor_index.py --check-only --evaluate
& $py -m pytest -q -rs -k "not test_docker_image_builds_and_serves"
npm.cmd test --prefix frontend
npm.cmd run typecheck --prefix frontend
npm.cmd run lint --prefix frontend
npm.cmd run build --prefix frontend
npm.cmd audit --prefix frontend
npm.cmd audit --omit=dev --prefix frontend
```

Use the offline flag after populating the weights cache. The production build writes generated assets to `frontend/dist`. Restart a running backend after rebuilding if it was started before those assets existed. For optional local container verification, start the Docker engine and run the excluded test separately.

## Limits and next actions

- Keep backups of valuable chats. Storage remains a per-section browser snapshot under a lock. Very large histories consume local quota and rendering time. Work still in memory, including text currently streaming, may disappear if the browser closes. A warning cannot guarantee recovery.
- Conflicting tabs require manual reconciliation. IndexedDB supplies a lock where Web Locks are unavailable. The real browser checks used Edge on loopback. Private browsing, LAN HTTP, Safari, physical phones and a screen reader were not verified.
- Provider quota and search availability can change. A retrieved page or matching number does not prove factual support. Check the passages and official pages before relying on time-sensitive claims. Missing vector weights cause degraded BM25 retrieval. The default cache is temporary.
- The two excluded platform checks and hosted CI require other environments. Python 3.14 compatibility is unverified. No separate production or multi-user sign-off is implied.
- For day-to-day use no migration, retraining or new installation is required on this machine. Start the two terminals above. Export older work from its original site origin before changing ports or hosts.

## File inventory

Compared by SHA-256 with the source checkpoint. All ten files under `backend/artifacts`, including both trained models and the shipped index, match the backup. The knowledge and data directories also match. No existing source file was removed. The original environment and private database files are outside this comparison. No real credentials are included here.

### Created (2)

- `backend/tests/test_guest_quality.py`
- `docs/CAREER_BHAIYA_V3_LOCAL_IMPLEMENTATION.md`

### Modified (51)

- `.env.example`
- `.github/workflows/ci.yml`
- `.gitignore`
- `README.md`
- `backend/app/main.py`
- `backend/app/mentor/pipeline.py`
- `backend/app/mentor/prompts.py`
- `backend/app/mentor/retriever.py`
- `backend/app/schemas/mentor.py`
- `backend/app/schemas/workspace.py`
- `backend/app/services/workspace_service.py`
- `backend/constraints.txt`
- `backend/scripts/build_mentor_index.py`
- `backend/tests/mentor/test_langchain_pipeline.py`
- `backend/tests/mentor/test_saas_endpoints.py`
- `backend/tests/test_api.py`
- `backend/tests/test_career_assistant.py`
- `backend/tests/test_dual_provider_failover.py`
- `backend/tests/test_web_search.py`
- `backend/tests/test_workspace_db.py`
- `docs/AI_MENTOR_ARCHITECTURE.md`
- `docs/API.md`
- `docs/DEVELOPMENT.md`
- `docs/KNOWLEDGE_BASE.md`
- `frontend/src/components/common/BrandStartupLoader.tsx`
- `frontend/src/components/common/ToastContainer.tsx`
- `frontend/src/components/mentor/ChatComposer.tsx`
- `frontend/src/components/mentor/ChatMessageList.tsx`
- `frontend/src/components/mentor/MentorContextDrawer.tsx`
- `frontend/src/components/mentor/MentorStudio.tsx`
- `frontend/src/components/saved/SavedWorkspaceView.tsx`
- `frontend/src/components/settings/SettingsView.tsx`
- `frontend/src/hooks/useMentorChat.ts`
- `frontend/src/hooks/useTheme.ts`
- `frontend/src/hooks/useWorkspaceStore.ts`
- `frontend/src/main.tsx`
- `frontend/src/pages/WorkspacePage.tsx`
- `frontend/src/services/mentorService.ts`
- `frontend/src/services/runtime.ts`
- `frontend/src/services/workspaceCodec.ts`
- `frontend/src/styles/components.css`
- `frontend/src/styles/desk.css`
- `frontend/src/types/workspace.ts`
- `frontend/src/utils/chatContext.ts`
- `frontend/src/utils/guestConversations.ts`
- `frontend/src/utils/storage.ts`
- `frontend/tests/GuestConversations.test.ts`
- `frontend/tests/MentorFlow.test.tsx`
- `frontend/tests/WorkspaceFlows.test.tsx`
- `frontend/tests/setup.ts`
- `pyproject.toml`

The new local virtual environment, test caches, temporary logs and generated frontend bundle are excluded from the source inventory. Existing account modules, migrations, Dockerfile, Render config and deployment docs remain in place.
