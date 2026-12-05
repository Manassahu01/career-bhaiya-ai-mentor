# Career Bhaiya V3 — Complete Work Report

Prepared on December 3, 2026.

Project directory — `C:\Users\samik\Downloads\Career_Bhaiya_UI`

This report covers the implementation and subsequent quality assurance performed in this chat. It brings together the product work, code corrections, verification results, and remaining gaps. Results below refer to the recorded runs. This report-writing step reviewed those records and the current source files without repeating the full test suite.

## 1. Overall outcome

Career Bhaiya now has a V3 student workspace spanning eight destinations, an original SVG identity, light and dark themes, responsive navigation, a searchable guide library, interactive roadmaps, account-backed saved work, and an integrated AI assistant.

The local production build was served through FastAPI and checked in Edge. The assistant exercised real generation, retrieval, streaming, web search, and provider fallback. The placement predictor exercised its existing trained models. Account restoration was checked using an isolated test database and fresh browser sessions.

Hosting remains outside the verified scope. Deployment persistence, cross-tab write conflicts, and the environment-specific test skips are documented in Section 17.

## 2. Original scope and constraints

The original brief requested a full product transformation across design, frontend engineering, motion, backend integration, persistence, security, accessibility, and testing. The follow-up brief requested continuation from the exact interrupted state, correction of verified issues, and an accurate final report.

The work followed these constraints.

- Use the existing React, TypeScript, and FastAPI architecture where practical.
- Preserve the placement model, preprocessing, feature schema, and inference behavior.
- Retain the working LangChain and hybrid retrieval infrastructure.
- Base displayed activity and progress on actual workspace state.
- Keep credentials on the server.
- Make existing controls produce useful outcomes and handle failures.
- Test mobile and desktop routes and record unavailable checks.

## 3. Repository recovery and initial inspection

The inspection covered the frontend shell and routes, hooks, services, existing authentication, SQLite tables, API contracts, AI orchestration, model loading, retrieval artifacts, environment configuration, and deployment files.

The directory contains no Git metadata. Git branch, status, and diff commands confirmed that it is outside a Git working tree. An adjacent dated source archive, `Career_Bhaiya_UI_2026-12-02.zip`, supplied a read-only file comparison reference.

The final implementation comparison recorded 62 modified files, 19 added files, and zero missing files. That count preceded the creation of this comprehensive report. It excludes dependencies, generated build output, caches, local databases, and the private environment file. It cannot establish authorship or commit history.

The model binaries and other ML artifacts were compared with the archive. All 16 compared files under the archived ML implementation and artifacts matched byte for byte.

## 4. Brand identity and visual system

### Original identity

- Created an angular C mark suggesting a forward-moving path.
- Added a full SVG lockup and favicon.
- Used “Your next chapter starts here.” for the overview.
- Applied “Learn. Build. Become.” in the brand system and footer.
- Implemented the mark for both light and dark backgrounds.

### Midnight Editorial design

The application uses a charcoal navigation rail, warm paper backgrounds, terracotta actions, restrained borders, and editorial headings.

| Role | Implemented value or family |
| --- | --- |
| Light page | `#f8f7f3` |
| Light surface | `#ffffff` |
| Primary ink | `#171717` |
| Terracotta accent | `#dc7957` |
| Dark page | `#191918` |
| Dark surface | `#232321` |
| Dark text | `#f4f0e8` |
| Dark accent | `#ed9978` |
| Editorial type | Source Serif 4 |
| UI and body | DM Sans |
| Code | IBM Plex Mono |

Reusable tokens cover surfaces, semantic colors, type, spacing, corners, shadows, motion, and shell dimensions. The expanded sidebar is 232px, the collapsed sidebar is 72px, and the main content width caps at 1320px.

### Artwork and provenance

The overview uses a locally bundled Matterhorn photograph, composed with a sun and surveying details. The WebP asset is approximately 66 KB. Its public-domain provenance is documented in `frontend/ARTWORK.md`.

The visual finish review prompted corrections to mobile search height, roadmap order, cover-copy legibility, and repeated route labels. The reviewer marked all four findings resolved.

The product and design documentation was completed in `PRODUCT.md`, `DESIGN.md`, and `.impeccable/design.json`.

## 5. Application shell and navigation

The shell supports all eight workspaces through hash routes, direct navigation, refresh, and browser history. It includes a collapsible desktop sidebar, mobile navigation, account destinations, theme controls, route titles, and a global command palette.

The command palette opens through the keyboard shortcut and searches destinations. Dialog controls support focus management and Escape. The keyboard skip link focuses the main workspace while preserving the active route.

Mobile layouts use their own navigation and spacing. The browser verification covered narrow phones through large desktops.

## 6. Page-by-page implementation

| Workspace | Completed work |
| --- | --- |
| Overview | Personalized learning focus, actual completion progress, recent saved work, recent conversations, and useful next actions. Empty accounts receive actionable empty states. |
| AI Career Assistant | Conversation list, new chat, conversation search, Markdown, highlighted code, tables, source panels, copy, save, regenerate, stop, retry, streaming, and responsive composition. |
| Explore Careers | Editorial career catalog with search, category filters, skill requirements, learning direction, details, related paths, and resource destinations. |
| Learning Roadmap | Track selection, learning phases, editable milestones, custom tasks, completion tracking, guide links, and approval before adding generated plan tasks. |
| Resources | Searchable and filterable catalog backed by the real guide API, detail views, full Markdown reading, bookmarks, and loading/error recovery. |
| Placement Predictor | Restructured form, field help, validation, prediction loading, output, sensitivity information, sample profiles, and the synthetic-data notice. |
| Saved Workspace | Saved guides, replies, milestones, and conversation snapshots with filtering, reading, copying, and deletion. |
| Settings | Theme preference, streaming preference, account forms, profile editing, explicit profile-sharing consent, sync status/retry, and data controls. |

## 7. Motion, cursor, and startup

Framer Motion 14.14.0 supplies shared entrance and interaction behavior. The implementation uses route transitions, subtle content reveals, button press feedback, dialog transitions, save/copy feedback, and roadmap completion feedback. Native View Transitions support route entrance and exit where available.

The desktop cursor follows the mouse through spring values and changes context over interactive targets. Touch and reduced-motion conditions disable it.

The startup experience tracks three actual settlements.

1. Assistant availability.
2. Placement-model readiness.
3. Account-session initialization.

The loader appears when those checks remain pending after a short reveal grace period. Students can enter the workspace immediately through its early-entry control. Progress derives from completed checks.

A controlled browser test held the auth request open after the other checks completed. Progress stayed at 67%, and keyboard entry opened the workspace while the request remained pending.

A later inspection found that the overview artwork used a timeline attached to a clipped inner container. Page scroll produced no artwork movement. The correction assigns a named viewport timeline to the cover and drives the orbit and landscape from it. A browser check measured changing transforms during scroll.

The startup dialog also received focus containment, Escape dismissal, a progress label, and reduced-motion handling for its repeating decorative pulse.

## 8. Frontend structure and reliability

The code continues to use React 18, TypeScript, Vite, feature components, hooks, and a shared service layer.

| Area | Work performed |
| --- | --- |
| API access | Centralized typed requests distinguish HTTP failures, network failures, aborts, and malformed JSON. |
| State | Existing hooks manage workspace state and account hydration without a new state-management library. |
| Guide loading | Resources load lazily and expose loading, empty, success, and error states. |
| Markdown | Safe URL handling, rendered lists/tables, and highlighted code support assistant and guide content. |
| Dialogs | Shared focus handling, keyboard dismissal, and confirmation controls. |
| Clipboard | Shared helper reports copy success or failure. |
| Errors | User-facing text avoids internal stack traces and provider details. |
| Predictor requests | Request sequencing prevents older responses and timers from replacing newer input results. |

A React-key collision between account-related route instances was discovered during integration testing. Route-specific key prefixes corrected the duplicate instances and ambiguous controls.

## 9. FastAPI and guide integration

FastAPI serves the production frontend and the existing service endpoints.

| Endpoint or group | Purpose |
| --- | --- |
| `/live`, `/ready`, `/health` | Liveness and model readiness |
| `/model-info` | Loaded model information |
| `/predict` | Placement inference |
| `/api/chat` | Standard assistant response |
| `/api/chat/stream` | Streamed assistant response |
| `/api/career-plan` | Suggested learning plan |
| `/api/mentor/status` | Assistant readiness |
| `/api/knowledge` | Curated guide catalog |
| `/api/knowledge/{source_id}` | Full guide selected from the known catalog |
| `/api/auth/*` | Registration, login, session, logout, account operations |
| `/api/workspace/*` | User workspace persistence |

Broken resource destinations were replaced with real catalog-backed guide reading and appropriate supplemental links. Assistant citations open the referenced guide. The documentation shortcut opens the running API documentation, with a development proxy where needed.

## 10. AI, hybrid retrieval, and web search

The serving architecture uses LangChain, FastEmbed, a persisted FAISS index, BM25 lexical retrieval, Gemini generation, Groq fallback, and Tavily search.

The verified catalog contains 12 guides and 72 chunks. The running retriever reported the FastEmbed provider and the FAISS backend. Serving uses the persisted retrieval artifacts.

Live verification included an English SQL interview prompt with three curated references, a grounded Hinglish response, and a completed streamed response. Provider fallback was exercised by putting the primary provider into cooldown in an isolated process. The fallback returned a real response.

Automated checks cover transient failures, bounded retries, stream interruption, partial-response duplication, search failure, source handling, and prompt-injection sanitization. A longer live response interrupted during verification, which is retained as a limitation in the evidence.

Web search supports automatic routing and explicit on/off choices. Ordinary conceptual guidance can use internal retrieval without live search. Search, retrieval, and generation have distinct user feedback.

A real query asking for the official Python tutorial originally returned third-party cards. The follow-up correction recognizes explicit requests for supported publishers' official documentation, constrains Tavily's search domains, and checks the domains returned. Supported mappings cover Python, PostgreSQL, React, and TypeScript. Repeating the Python query rendered four cards on `docs.python.org`. Other publishers and general queries retain normal search ranking.

## 11. Accounts and persistence

Signed-in profiles, roadmaps, saved content, and conversations persist in SQLite. Guest data uses browser storage. Account writes wait for hydration and are serialized. Owner checks prevent a stale account request from writing under a newly active identity.

Additive migrations retain roadmap role, source-guide identity, saved-object metadata, and the selected track. Restoration handles older roadmap rows through existing templates where possible.

The account regression exercise used an isolated database. It created an account, updated a profile, selected Software Engineer, added and completed a milestone, saved a guide, generated and saved a reply, and saved a conversation. A clean browser login restored the resulting state.

The recorded result contained 16 roadmap tasks, three saved objects, and one conversation, with no recorded page errors. A further reload verified the cookie session and restored the profile and three saved objects after hydration.

The database passed `PRAGMA integrity_check` and `PRAGMA foreign_key_check` at schema migration version 3.

Profile sharing is off when omitted from an API payload or when no profile exists. Explicit consent can enable it. The workspace isolation test covers this behavior.

## 12. ML integrity

The placement model and preprocessing were inspected and validated. Both full and early model binaries, metadata, persisted retrieval artifacts, and the archived ML implementation matched the dated source archive.

The artifact validator loaded both Logistic Regression variants and reported the existing thresholds. A real browser prediction rendered 98.0% for the tested sample profile. That value describes one model response on synthetic data.

The frontend handles invalid inputs, malformed optional output, unavailable services, and overlapping prediction requests. The interface retains the dataset and non-causal interpretation notices.

## 13. Security and privacy work

The review inspected environment files, example credentials, ignore rules, frontend builds, API error text, and user-specific workspace access.

- Example credential fields were blank.
- A scan of 227 source/configuration/build files found none of the configured private key values outside the local environment file.
- Credentials were kept out of this report and test output.
- Account-state access required authentication.
- Anonymous workspace access returned 401.
- Invalid predictor data returned 422.
- Markdown and source links pass URL handling.
- Retrieved text remains untrusted context in the AI flow.
- Documentation now describes actual account conversation storage and provider processing.
- Deletion confirmations accurately describe workspace data.
- The missing Git history prevents determining whether credentials appeared in earlier commits.

These checks establish the observed behavior within the reviewed scope. A penetration test and hosted security assessment were outside the performed work.

## 14. Test results

### Frontend

| Check | Recorded result |
| --- | --- |
| TypeScript | Passed through the production build |
| Vite production build | Passed |
| Vitest | 26 tests passed across four files |
| Standalone Oxlint 1.96.0 | 70 source/test files, 96 rules, zero diagnostics |
| Configured npm lint command | Absent |

The final production output included a separate resources chunk and React, motion, and Markdown vendor chunks. Node emitted localStorage experimental warnings during Vitest. The tests completed successfully.

### Backend

| Check | Recorded result |
| --- | --- |
| Full pytest run before final focused corrections | 362 passed, 2 skipped in 134.17 seconds |
| Final targeted run after search, consent, and documentation changes | 27 passed in 9.58 seconds |
| Ruff on final Python source | Passed |
| Model artifact validator | Passed |
| SQLite integrity and foreign-key checks | Passed |

The final targeted run covered web search, workspace persistence, and release readiness. It includes the new official-publisher filtering regression. The previous full-suite count and final targeted count are separate runs and must not be added together.

### Environment-specific skips

- Docker smoke testing skipped because Docker was unavailable.
- The Unix privilege-drop test skipped because Windows could not drop privileges in the required way.

## 15. Browser and integration evidence

The final responsive matrix covered all eight routes at 360, 390, 430, 768, 1366, 1440, and 1920 pixels. All 56 combinations completed with no detected horizontal overflow or console errors.

Additional browser checks covered theme switching, sidebar collapse, mobile navigation, command search, hover cursor state, guide reading, saved objects, live chat, the predictor, scroll animation, reduced motion, and keyboard entry.

A controlled 503 response from the guide catalog exposed the error state. Selecting Retry restored the real guide list.

The live API smoke check returned 200 for the homepage, readiness, liveness, health, model information, assistant status, guide catalog, and guest session status. Assistant status reported readiness, streaming support, web search availability, 12 documents, and 72 chunks.

Test accounts and account-writing integration probes used isolated scratch SQLite databases. The normal preview used the original application database location.

## 16. Deployment and documentation work

The Docker context was corrected to include the knowledge directory. SQLite storage in the image uses a writable location under `/var/lib/career-bhaiya`, suitable for a persistent volume.

Deployment documentation explains database backup, storage migration, volume reuse, and Render's persistent-disk requirement. The supplied free Render blueprint has no attached disk.

README corrections describe SQLite account storage, conversation persistence, current retrieval, and the public assistant response shape. Development instructions preserve an existing environment file. The invalid cycler dependency constraint was corrected to 0.12.1 during environment recovery.

Product truth, visual tokens, artwork provenance, implementation results, and the file inventory are documented in their respective repository files.

## 17. Remaining limitations and incomplete verification

| Area | Current limit |
| --- | --- |
| Cloud deployment | No successful hosted deployment was performed or claimed. |
| Durable hosted accounts | Requires persistent SQLite storage. The supplied free Render configuration lacks an attached disk. |
| Concurrent editing | Independent tabs editing the same account section can overwrite one another. Conflict resolution is absent. |
| Containers | Docker execution remains unverified in this environment. |
| Unix behavior | Privilege-drop behavior remains unverified on Windows. |
| Browser coverage | Browser automation used Edge. Other browser engines were outside the recorded verification. |
| AI availability | Provider rate limits, latency, failures, and interrupted streams remain external dependencies. |
| Search authority | Publisher restrictions cover recognized official-documentation requests. General search ranking can return secondary sources. |
| Model applicability | The dataset is synthetic. Estimates have no established real-world student-placement validity. |
| History audit | Git history and attribution are unavailable in this downloaded directory. |
| Frontend lint workflow | Standalone lint passed, but the package has no npm lint script. |

The implemented workflows are locally usable. The limits above should be resolved or accepted in the context of the intended hosting environment before making broader production claims.

## 18. Local setup and operation

Use Python 3.12.3 to match the model artifact environment and Node.js 22 or later. Run from the project directory in PowerShell.

```powershell
py -3.12 -c "import sys; assert sys.version_info[:3] == (3, 12, 3), sys.version"
py -3.12 -m venv .venv-v3
.\.venv-v3\Scripts\python.exe -m pip install -r backend\requirements-dev.txt -c backend\constraints.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv-v3\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Populate the server-side Gemini and Groq keys for generation and fallback, and the Tavily key for web search, on a fresh setup. Preserve the current environment file when resuming an existing setup.

Open [Career Bhaiya locally](http://127.0.0.1:8000/). For durable local account storage, configure `CAREER_BHAIYA_DB_PATH` with an absolute database path. Back up existing data before changing the location. The default local database is in the operating system's temporary directory.

For frontend development, run the backend above and use a second terminal.

```powershell
npm.cmd --prefix frontend run dev
```

Open the Vite address shown in that terminal. The configured development proxy connects frontend calls to FastAPI.

### Reproduce the standard checks

```powershell
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
.\.venv-v3\Scripts\python.exe -m ruff check .
.\.venv-v3\Scripts\python.exe -m pytest -q
$env:PYTHONPATH = "backend"
.\.venv-v3\Scripts\python.exe -m app.ml.artifacts
```

The full pytest command may repeat the documented platform skips. The standalone Oxlint run used a temporary npm installation and added no project dependency.

## 19. Supporting records

| File | Content |
| --- | --- |
| [Implementation and verification](CAREER_BHAIYA_V3.md) | Focused implementation status, checks, operating limits, and archive comparison |
| [Product definition](../PRODUCT.md) | Audience, tasks, persistence, and brand purpose |
| [Design system](../DESIGN.md) | Visual tokens and application rules |
| [Design metadata](../.impeccable/design.json) | Design sidecar |
| [Artwork provenance](../frontend/ARTWORK.md) | Photograph source and licensing |
| [Development guide](DEVELOPMENT.md) | Setup, development, checks, and index commands |
| [Deployment guide](DEPLOYMENT.md) | Image, serving, and database storage |
| [AI architecture](AI_MENTOR_ARCHITECTURE.md) | Retrieval, generation, search, and provider integration |
| [API reference](API.md) | API contracts and behaviors |

Temporary browser probes, screenshots, isolated test databases, and logs were produced under the task's temporary directory. They are working evidence and can be removed by operating-system cleanup. This report and the repository verification document preserve their material outcomes.

## 20. Implementation file inventory

The following inventory is carried from the final source-archive comparison. It describes the accumulated implementation through the end of QA. This comprehensive report adds one further Markdown file.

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
