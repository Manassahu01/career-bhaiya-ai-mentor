# Career Bhaiya V3 implementation and verification

Verified locally on December 3, 2026.

## Overall health

The local production build serves all eight workspaces. The final browser pass exercised navigation, the responsive shell, account restoration, and a real model prediction. Signed-in workspace data survived a fresh login and a subsequent cookie-authenticated page reload. The remaining verification gaps concern hosting, platforms, and concurrent editing, as described below.

## Product and architecture

The eight workspaces share a React and TypeScript shell with hash routes, account navigation, command search, theme preferences, and reduced-motion support. The overview draws its next actions from the student's roadmap, saved items, and assistant history. The SVG identity and locally bundled mountain collage work across the desktop and mobile compositions.

The FastAPI application serves both the production frontend and the API. The placement predictor uses the existing model, feature order, preprocessing, and inference service. The assistant uses the existing LangChain retrieval path with FastEmbed, FAISS, and BM25. The interface can show retrieval, web search, and generation as separate stages. Students can open the curated guide behind a citation or follow a web source to its original destination.

## Feature coverage

| Workspace | Implemented workflow |
| --- | --- |
| Overview | Continue a learning track and open recent work from actual workspace state. |
| AI Career Assistant | Start and search conversations, stream or stop a reply, retry or regenerate, read citations, and save guidance. |
| Explore Careers | Search and filter career paths, inspect skills, and open related paths and resources. |
| Learning Roadmap | Choose a track, edit milestones, approve suggested tasks, record completion, and reopen linked guides. |
| Resources | Search and filter the curated catalog, read guide content, and bookmark it. |
| Placement Predictor | Edit a student profile, run the existing model, and inspect the estimate and sensitivity information. |
| Saved Workspace | Filter and read saved guides, milestones, assistant replies, and conversation snapshots. |
| Settings | Manage appearance, streaming, accounts, profile consent, and workspace data. |

## Defects addressed

| Finding | Implementation |
| --- | --- |
| Loading a signed-in account could write browser defaults before its existing data arrived. | Account writes wait for hydration, serialize subsequent saves, and check the active account. Browser guest data stays separate. |
| A fresh browser could lose the selected track, resource references, and saved object types. | Additive SQLite migrations retain those fields. Older task rows can still be matched to the existing roadmap templates. |
| Resource links pointed at missing remote files. | The library opens Markdown guides from the backend's own catalog. The guide endpoint accepts known catalog identifiers. |
| A slower prediction could replace a more recent result. | The predictor checks request order before applying a response or changing its pending state. |
| The container build excluded the source guides, and account storage needed a durable location. | The Docker context includes the knowledge directory. The image uses a writable SQLite location suitable for a persistent volume. |
| The overview artwork tracked an inner clipping container, so its position stayed fixed during page scroll. | Both artwork layers now use the cover's viewport timeline. Edge measured a changing transform during scroll and disabled it with reduced motion. |
| The slow-start dialog allowed keyboard focus behind the overlay. | The dialog focuses its early-entry button, contains tab navigation, supports Escape, and labels its progress indicator. Its decorative pulse respects reduced motion. |
| An explicit request for the official Python tutorial produced third-party citations. | Recognized requests for official project documentation now constrain the search to the publisher and verify the returned domains. The same live query rendered four links on the Python documentation domain. |
| An API client could inadvertently enable profile sharing by omitting the consent field. | Omitted consent and missing profiles default to off. The account isolation test covers both omission and explicit opt-in. |
| Two deletion confirmations and sections of the README described browser-only storage for signed-in users. | The confirmations describe the workspace being changed. The README explains guest storage, account persistence, and the active retrieval implementation. |

## Verification

| Check | Observed result |
| --- | --- |
| Frontend | TypeScript and the Vite production build passed. All 26 Vitest tests passed, including interrupted streams, retry, source rendering, and invalid predictor responses. Standalone Oxlint 1.96.0 checked 70 source and test files against 96 rules with zero diagnostics. |
| Backend | The recovered full-suite log recorded 362 passes and two platform skips under Python 3.12.3. After the search, consent, and documentation corrections, the web-search, SQLite workspace, and release-readiness modules were run again. They passed all 27 checks, including the new publisher-filter regression. Ruff passed on the final Python source. |
| Responsive browser | Edge loaded all eight routes at 360, 390, 430, 768, 1366, 1440, and 1920 pixels. The 56 route and width combinations produced no detected horizontal overflow or uncaught browser errors. |
| Live browser controls | The predictor rendered the API's probability for a sample profile. The keyboard skip link focused the main workspace and preserved the current route. Explicit web search rendered four external citation links. |
| Motion and failure recovery | Edge held the auth request open while the other two startup probes completed. Progress stayed at 67% and pressing Enter opened the workspace before auth completed. The desktop cursor reacted to hover and disappeared in reduced-motion mode. The guide catalog recovered from an induced 503 through its Retry button. |
| Persistence | A new account created on an isolated SQLite database restored its profile, selected roadmap, custom milestone, completion state, three saved objects, and one conversation after login in a clean browser. |
| Assistant | Live checks returned a grounded Hinglish answer and a completed streamed answer. The serving index identified itself as FastEmbed with FAISS, with 12 guides and 72 chunks. Gemini answered a SQL interview prompt with three curated sources. A process-local primary-provider cooldown exercised the live Groq fallback. A longer live stream also interrupted during verification. |
| API and data integrity | Readiness, health, model info, mentor status, guest session status, and the guide catalog returned 200. Anonymous account state returned 401 and invalid predictor input returned 422. The account-test database passed SQLite integrity and foreign-key checks at migration version 3. The artifact validator loaded the full and early models. Both model binaries, preprocessing code, metadata, and persisted retrieval artifacts match the dated source archive. |
| Secret handling | The configured keys appeared in none of the 227 source, configuration, and built files scanned outside the local environment file. Example credential fields were blank. The supplied directory contained no Git metadata for a history audit. |

## Operating limits

Docker was unavailable for the container smoke test. Windows could not run the Unix privilege-drop test. The frontend package has no lint command configured. Browser verification used Edge. The hosted deployment was outside this local verification.

Unrecognized publishers and general research queries use normal search ranking. Provider availability and the completion of an individual stream depend on the external service. Simultaneous edits to the same account section in separate tabs can overwrite one another. The project has no cross-tab conflict resolution. The predictor is calibrated on synthetic data and its probabilities do not establish a student's real-world placement chances.

SQLite account data survives a deployment replacement only when the database is on persistent storage. The supplied free Render blueprint has no disk attached. Back up an existing database before changing its storage location. See the [deployment guide](DEPLOYMENT.md).

## Run locally on Windows

From the project root in PowerShell, use Python 3.12.3 to match the model build and Node.js 22 or later. On a fresh setup, use a dedicated environment for these pinned dependencies.

```powershell
py -3.12 -c "import sys; assert sys.version_info[:3] == (3, 12, 3), sys.version"
py -3.12 -m venv .venv-v3
.\.venv-v3\Scripts\python.exe -m pip install -r backend\requirements-dev.txt -c backend\constraints.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv-v3\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open the [local workspace](http://127.0.0.1:8000/). Preserve the existing local environment file. On a fresh setup, populate the server-side Gemini and Groq keys for generation and fallback, and the Tavily key for live web search before starting the server. The predictor and curated guides can run independently. Set `CAREER_BHAIYA_DB_PATH` to an absolute path for durable local account data. This workspace's existing preview uses the original database location.

## File inventory

Git branch, status, and diff commands confirmed this directory is outside a Git working tree. The read-only comparison uses the adjacent `Career_Bhaiya_UI_2026-12-02.zip` as a local reference. It cannot establish commit or author history. The inventory omits dependencies, generated build output, caches, local databases, and the private environment file. Text comparisons normalize CRLF.

The reference comparison found 62 modified files, 19 added files, and 0 missing files. Paths in the table are relative to the project.

| Change | Directory | Files |
| --- | --- | --- |
| Modified | `.` | `.dockerignore`, `.env.example`, `Dockerfile`, `README.md` |
| Modified | `backend` | `constraints.txt` |
| Modified | `backend/app` | `main.py` |
| Modified | `backend/app/api` | `dependencies.py` |
| Modified | `backend/app/api/routes` | `mentor.py`, `workspace.py` |
| Modified | `backend/app/db` | `database.py` |
| Modified | `backend/app/mentor` | `pipeline.py`, `web_search.py` |
| Modified | `backend/app/schemas` | `workspace.py` |
| Modified | `backend/app/services` | `workspace_service.py` |
| Modified | `backend/tests` | `test_career_assistant.py`, `test_release_readiness.py`, `test_web_search.py`, `test_workspace_db.py` |
| Modified | `docs` | `DEPLOYMENT.md`, `DEVELOPMENT.md`, `PROJECT_STRUCTURE.md` |
| Modified | `frontend` | `index.html`, `package-lock.json`, `package.json`, `vite.config.ts` |
| Modified | `frontend/public` | `favicon.svg` |
| Modified | `frontend/src` | `main.tsx` |
| Modified | `frontend/src/app` | `AppLayout.tsx` |
| Modified | `frontend/src/components/common` | `ConfirmDialog.tsx`, `Icon.tsx`, `MarkdownRenderer.tsx`, `Navbar.tsx`, `Sidebar.tsx`, `ToastContainer.tsx` |
| Modified | `frontend/src/components/dashboard` | `OverviewDashboard.tsx` |
| Modified | `frontend/src/components/explore` | `DomainCompass.tsx`, `ExploreCareersView.tsx` |
| Modified | `frontend/src/components/mentor` | `ChatMessageList.tsx`, `MentorStudio.tsx` |
| Modified | `frontend/src/components/predictor` | `PlacementSimulator.tsx`, `PredictionStage.tsx` |
| Modified | `frontend/src/components/resources` | `ResourcesView.tsx` |
| Modified | `frontend/src/components/roadmap` | `CareerPlanAssistantPanel.tsx`, `RoadmapView.tsx` |
| Modified | `frontend/src/components/saved` | `SavedWorkspaceView.tsx` |
| Modified | `frontend/src/components/settings` | `SettingsView.tsx` |
| Modified | `frontend/src/hooks` | `useMentorChat.ts`, `usePlacementSimulator.ts`, `useTheme.ts`, `useWorkspaceStore.ts` |
| Modified | `frontend/src/pages` | `WorkspacePage.tsx` |
| Modified | `frontend/src/services` | `apiClient.ts`, `mentorService.ts`, `workspaceService.ts` |
| Modified | `frontend/src/styles` | `components.css`, `layout.css`, `tokens.css` |
| Modified | `frontend/src/types` | `workspace.ts` |
| Modified | `frontend/tests` | `MentorFlow.test.tsx`, `PredictorFlow.test.tsx`, `WorkspaceFlows.test.tsx`, `setup.ts` |
| Added | `.` | `DESIGN.md`, `PRODUCT.md` |
| Added | `.impeccable` | `design.json` |
| Added | `docs` | `CAREER_BHAIYA_V3.md` |
| Added | `frontend` | `ARTWORK.md` |
| Added | `frontend/public` | `career-bhaiya.svg` |
| Added | `frontend/src/assets` | `matterhorn.webp` |
| Added | `frontend/src/components/common` | `BrandStartupLoader.tsx`, `CommandPalette.tsx`, `MotionPrimitives.tsx`, `PointerFollower.tsx`, `useClipboard.ts`, `useDialogFocus.ts` |
| Added | `frontend/src/components/dashboard` | `SummitArtwork.tsx` |
| Added | `frontend/src/components/resources` | `GuideReader.tsx` |
| Added | `frontend/src/services` | `workspaceCodec.ts` |
| Added | `frontend/src/styles` | `desk.css`, `summit.css`, `workspace.css` |
