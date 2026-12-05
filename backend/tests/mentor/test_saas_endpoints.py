"""Tests for SaaS AI Mentor endpoints: /api/mentor/status, /api/knowledge, /api/chat/stream, and profile opt-in."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from google.genai import types as genai_types
from langchain_core.documents import Document

from app import main as service
from app.mentor.retriever import KnowledgeRetriever
from app.services.mentor_service import CareerAssistantService

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent
FAKE_KEY = "AIzaSyFakeSaasTestKey_1234567890"


class _FakeModels:
    def __init__(self, handler):
        self._handler = handler
        self.calls = []

    def generate_content(self, *, model, contents, config=None):
        self.calls.append({"model": model, "contents": contents, "config": config})
        return self._handler(model=model, contents=contents, config=config)


class _FakeClientFactory:
    def __init__(self, handler):
        self.models = _FakeModels(handler)

    def __call__(self, *, api_key=None, http_options=None, **kwargs):
        return self


def _ok_response(text: str) -> genai_types.GenerateContentResponse:
    return genai_types.GenerateContentResponse(
        candidates=[
            genai_types.Candidate(
                content=genai_types.Content(
                    role="model",
                    parts=[genai_types.Part.from_text(text=text)],
                )
            )
        ]
    )


def _sys_text(config) -> str:
    sys_instr = getattr(config, "system_instruction", "")
    if isinstance(sys_instr, str):
        return sys_instr
    return "\n".join(getattr(p, "text", "") or "" for p in getattr(sys_instr, "parts", []))


def test_mentor_status_and_knowledge_catalog_endpoints():
    env = {"GEMINI_API_KEY": FAKE_KEY, "GEMINI_MODEL": "gemini-3.5-flash-lite"}
    factory = _FakeClientFactory(lambda **_: _ok_response("ok"))
    retriever = KnowledgeRetriever.from_documents(
        [
            Document(
                page_content="Focus on SQL joins, CTEs, and analytics case studies.",
                metadata={
                    "title": "Data Roles Guide",
                    "category": "career_paths",
                    "source_id": "kb-career-data-roles",
                    "source_path": "career_paths/data_roles_overview.md",
                },
            )
        ]
    )
    assistant = CareerAssistantService(
        environ=env,
        client_factory=factory,
        dotenv_path=REPO_ROOT / ".nonexistent.env",
        retriever=retriever,
    )
    app = service.create_app(environ=env, assistant_service=assistant)
    client = TestClient(app)

    st = client.get("/api/mentor/status")
    assert st.status_code == 200
    st_body = st.json()
    assert st_body["api_key_configured"] is True
    assert st_body["assistant_ready"] is True
    assert "primary_provider" not in st_body
    assert "gemini" not in st.text.lower()
    assert st_body["knowledge_index_loaded"] is True
    assert st_body["streaming_supported"] is True
    assert FAKE_KEY not in st.text

    from app.api.routes.mentor import diagnostics_router
    app.include_router(diagnostics_router)
    diag = client.get("/api/internal/mentor-diagnostics")
    assert diag.status_code == 200
    assert diag.json()["primary_model"] == "gemini-3.5-flash-lite"

    kb = client.get("/api/knowledge")
    assert kb.status_code == 200
    kb_body = kb.json()
    assert kb_body["document_count"] >= 6
    assert any(d["source_id"] == "kb-skills-roadmap" for d in kb_body["documents"])


def test_chat_stream_emits_sse_meta_token_and_done_events():
    env = {"GEMINI_API_KEY": FAKE_KEY, "GEMINI_MODEL": "gemini-3.5-flash-lite"}
    factory = _FakeClientFactory(lambda **_: _ok_response("Use SQL CTEs and window functions cleanly."))
    retriever = KnowledgeRetriever.from_documents(
        [
            Document(
                page_content="SQL CTEs and window functions are essential for Data Analyst interviews.",
                metadata={
                    "title": "Technical Skills Roadmap",
                    "category": "skills",
                    "source_id": "kb-skills-roadmap",
                    "source_path": "skills/analytics_and_ml_roadmap.md",
                },
            )
        ],
        min_score=0.08,
    )
    assistant = CareerAssistantService(
        environ=env,
        client_factory=factory,
        dotenv_path=REPO_ROOT / ".nonexistent.env",
        retriever=retriever,
    )
    app = service.create_app(environ=env, assistant_service=assistant)
    client = TestClient(app)

    res = client.post(
        "/api/chat/stream",
        json={"message": "How should I practice SQL CTEs and window functions?", "history": []},
    )
    assert res.status_code == 200
    assert "text/event-stream" in res.headers["content-type"]
    text = res.text
    assert "event: meta" in text
    assert "event: token" in text
    assert "event: done" in text
    assert "kb-skills-roadmap" in text
    assert "Use SQL CTEs and window functions cleanly." in text


def test_opt_in_profile_context_included_when_provided_and_strictly_validated():
    env = {"GEMINI_API_KEY": FAKE_KEY, "GEMINI_MODEL": "gemini-3.5-flash-lite"}
    factory = _FakeClientFactory(lambda **_: _ok_response("Tailored ML Engineer study plan ready."))
    assistant = CareerAssistantService(
        environ=env,
        client_factory=factory,
        dotenv_path=REPO_ROOT / ".nonexistent.env",
        retriever=KnowledgeRetriever.empty(),
    )
    app = service.create_app(environ=env, assistant_service=assistant)
    client = TestClient(app)

    res = client.post(
        "/api/chat",
        json={
            "message": "What projects fit my target?",
            "history": [],
            "profile_context": {
                "education_level": "BTech CSE",
                "target_role": "ML Engineer",
                "current_skills": "Python, FastAPI",
                "career_goals": "Ship end-to-end deployed ML systems",
            },
        },
    )
    assert res.status_code == 200
    sys_prompt = _sys_text(factory.models.calls[0]["config"])
    assert "student_shared_profile" in sys_prompt
    assert "ML Engineer" in sys_prompt
    assert "FastAPI" in sys_prompt

    # Predictor fields injected inside profile_context are rejected cleanly (extra="forbid")
    bad = client.post(
        "/api/chat",
        json={
            "message": "Help",
            "history": [],
            "profile_context": {"target_role": "SDE", "exam_score": 90},
        },
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "invalid_input"


def test_career_plan_endpoint_generates_validated_tasks_with_sources_and_isolates_predictor():
    env = {"GEMINI_API_KEY": FAKE_KEY, "GEMINI_MODEL": "gemini-3.5-flash-lite"}
    plan_json = """```json
    {
      "summary": "Focus on SQL fluency, clean pandas EDA, and deployment hygiene.",
      "tasks": [
        {
          "category": "skills",
          "milestone": "Phase 1 · SQL",
          "title": "Practice SQL window functions, CTEs, and multi-table joins",
          "rationale": "Core data analyst interview foundation"
        },
        {
          "category": "projects",
          "milestone": "Phase 2 · Portfolio",
          "title": "Build a cohort retention analysis notebook and executive memo",
          "rationale": "Demonstrates structured problem solving"
        },
        {
          "category": "interview",
          "milestone": "Phase 3 · Readiness",
          "title": "Prepare a 1-page ATS resume and 4 STAR stories",
          "rationale": "Supports technical and HR rounds"
        }
      ]
    }
    ```"""
    factory = _FakeClientFactory(lambda **_: _ok_response(plan_json))
    retriever = KnowledgeRetriever.from_documents(
        [
            Document(
                page_content="Master SQL joins, CTEs, window functions, and Python pandas for Data Analyst roles.",
                metadata={
                    "title": "Technical Skills Roadmap",
                    "category": "skills",
                    "source_id": "kb-skills-roadmap",
                    "source_path": "skills/analytics_and_ml_roadmap.md",
                },
            )
        ],
        min_score=0.08,
    )
    assistant = CareerAssistantService(
        environ=env,
        client_factory=factory,
        dotenv_path=REPO_ROOT / ".nonexistent.env",
        retriever=retriever,
    )
    app = service.create_app(environ=env, assistant_service=assistant)
    client = TestClient(app)

    assistant.session_store.append_exchange("shared", user_message="private student topic", assistant_reply="private reply")
    assert client.post("/api/career-plan", json={"target_role": "Data Analyst", "session_id": "shared"}).status_code == 422
    res = client.post(
        "/api/career-plan",
        json={
            "target_role": "Data Analyst",
            "current_skills": "Excel basics",
            "career_goals": "Summer internship preparation",
            "education_level": "BCA final year",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["grounding_mode"] == "knowledge_grounded"
    assert "private student topic" not in str(factory.models.calls[0])
    assert len(assistant.session_store.get_history("shared")) == 2
    assert len(body["tasks"]) == 3
    assert body["tasks"][0]["category"] == "skills"
    assert any(s["source_id"] == "kb-skills-roadmap" for s in body["sources"])
    assert "0.9716" not in _sys_text(factory.models.calls[0]["config"])

    # Predictor fields rejected cleanly
    rejected = client.post("/api/career-plan", json={"target_role": "Data Analyst", "exam_score": 88})
    assert rejected.status_code == 422
    assert rejected.json()["error"]["code"] == "invalid_input"


def test_career_plan_handles_invalid_ai_json_with_502_and_missing_key_with_503():
    env = {"GEMINI_API_KEY": FAKE_KEY, "GEMINI_MODEL": "gemini-3.5-flash-lite"}
    factory = _FakeClientFactory(lambda **_: _ok_response("Not valid JSON plan output at all."))
    assistant = CareerAssistantService(
        environ=env,
        client_factory=factory,
        dotenv_path=REPO_ROOT / ".nonexistent.env",
        retriever=KnowledgeRetriever.empty(),
    )
    client = TestClient(service.create_app(environ=env, assistant_service=assistant))
    bad_ai = client.post("/api/career-plan", json={"target_role": "Data Analyst"})
    assert bad_ai.status_code == 502
    assert bad_ai.json()["error"]["code"] == "provider_invalid_response"

    unconfigured = CareerAssistantService(
        environ={},
        client_factory=factory,
        dotenv_path=REPO_ROOT / ".nonexistent.env",
        retriever=KnowledgeRetriever.empty(),
    )
    client_no_key = TestClient(service.create_app(environ={}, assistant_service=unconfigured))
    no_key_res = client_no_key.post("/api/career-plan", json={"target_role": "Data Analyst"})
    assert no_key_res.status_code == 503
    assert no_key_res.json()["error"]["code"] == "chat_not_configured"
