# Career Bhaiya

### Learn. Build. Become.

Career Bhaiya is a student workspace for exploring career paths, planning skills, and getting practical guidance from an AI career assistant. It brings career discovery, curated learning resources, a personal roadmap, and a placement simulator into one place.

[Repository](https://github.com/Manassahu01/career-bhaiya-ai-mentor) · [Development guide](docs/DEVELOPMENT.md) · [API reference](docs/API.md) · [Architecture](docs/ARCHITECTURE.md)

![Career Bhaiya workspace overview](docs/screenshots/dashboard.png)

## What you can do

- **Explore careers** and compare the skills associated with different roles.
- **Build a roadmap** by choosing a learning track and tracking milestones.
- **Ask the AI mentor** for career guidance in English or Hinglish, with curated sources and optional web search.
- **Save your work** including resources, insights and conversations in your guest workspace.
- **Try the placement simulator** to see how the project's models respond to different student inputs.

The current application runs as a guest workspace. Login and registration are marked as coming soon. Guest data is stored locally in the browser, so availability depends on that browser's storage.

## AI mentor

The assistant combines curated career guides with hybrid retrieval. It supports streamed replies, source references, optional live web search, and Gemini and Groq provider routing. Provider keys are configured on the backend. The assistant can also suggest a career plan for the student to review.

## Placement simulator

The simulator uses two prebuilt models. The full model includes an exam score, while the early model is selected when that score is omitted. The underlying dataset appears synthetic and its origin and label definition have not been verified. Results are demonstrations of model behaviour and are not validated predictions for real students. The early model has not been validated for use before exams. Model explanations describe sensitivity, not causal effects. See the [dataset card](docs/reports/DATASET_CARD.md) and [model evaluation](docs/reports/MODEL_EVALUATION.md) and [generated model summary](docs/reports/GENERATED_MODEL_SUMMARY.md).

## Tech stack

| Area | Technology |
| --- | --- |
| Frontend | React, TypeScript, Vite, Vitest |
| Backend | Python, FastAPI, Pydantic |
| AI and retrieval | LangChain, Gemini, Groq, FastEmbed, FAISS, BM25, optional Tavily search |
| Placement models | scikit-learn, pandas, NumPy |
| Delivery | Docker, GitHub Actions, Render configuration |

## Getting started

**Requirements**

- Python 3.12 and Node.js 22.12 or later
- npm and Git
- A Gemini and/or Groq API key to use live AI responses

Clone the repository and install the backend dependencies:

```bash
git clone https://github.com/Manassahu01/career-bhaiya-ai-mentor.git
cd career-bhaiya-ai-mentor
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt -c backend/constraints.txt
cp .env.example .env
```

On Windows PowerShell, create and activate the environment with `py -3.12 -m venv .venv` and `.\.venv\Scripts\Activate.ps1`, and copy the example with `Copy-Item .env.example .env`. See the [development guide](docs/DEVELOPMENT.md) for Windows setup and the FastEmbed cache instructions.

Set `GEMINI_API_KEY` and/or `GROQ_API_KEY` in your local `.env`. `TAVILY_API_KEY` is optional for live web search. Keep your `.env` and keys private.

Install the frontend dependencies:

```bash
npm ci --prefix frontend
```

Start the backend and frontend in separate terminals:

```bash
python -m uvicorn app.main:app --app-dir backend --no-proxy-headers
```

```bash
npm run dev --prefix frontend -- --host 127.0.0.1 --strictPort
```

Open `http://127.0.0.1:5173`. The backend API documentation is available at `http://127.0.0.1:8000/docs`.

For a single-server production build, run `npm run build --prefix frontend`, then start the backend and open `http://127.0.0.1:8000`.

## Checks

```bash
python -m ruff check .
python -m pytest -q -rs -k "not test_docker_image_builds_and_serves"
npm run lint --prefix frontend
npm run typecheck --prefix frontend
npm test --prefix frontend
npm run build --prefix frontend
```

The [development guide](docs/DEVELOPMENT.md) covers artifact validation, semantic index checks, and additional setup details.

## Project structure

```text
backend/app/          FastAPI routes, services, mentor and ML serving
backend/knowledge/    Curated career guides
backend/artifacts/    Model and mentor index artifacts
backend/training/     Offline training and evaluation tools
backend/tests/        Backend and model tests
frontend/src/         React application
frontend/tests/       Frontend tests
docs/                 Guides, architecture and model reports
```

## License

The project code is available under the [MIT License](LICENSE). The placement dataset has unverified provenance and licensing, as described in the dataset card.

