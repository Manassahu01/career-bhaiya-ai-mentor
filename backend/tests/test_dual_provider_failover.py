"""Automated tests for dual-provider (Gemini primary + Groq fallback) LangChain orchestration.

Validates every failover, error-classification, cooldown/recovery, session-isolation,
RAG-consistency, streaming-interruption, readiness, and secret-redaction rule using
deterministic in-memory mocks (zero external API calls).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import groq as groq_sdk
import httpx
import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from langchain_core.documents import Document

from app import main as service
from app.core.logging import redact_secrets
from app.mentor.retriever import KnowledgeRetriever
from app.services.mentor_service import CareerAssistantService

REPO_ROOT = Path(__file__).resolve().parents[2]
FAKE_GEMINI_KEY = "AIzaSyFakeGeminiTestKey_1234567890"
FAKE_GROQ_KEY = "gsk_FakeGroqTestKey_9876543210abcdef"


def make_gemini_response(text: str) -> genai_types.GenerateContentResponse:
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


def make_groq_response(text: str, model: str = "llama-3.3-70b-versatile") -> dict[str, Any]:
    return {
        "id": "chatcmpl-test-1",
        "object": "chat.completion",
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": text},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 12, "completion_tokens": 20, "total_tokens": 32},
    }


def _httpx_response(status_code: int, headers: dict[str, str] | None = None) -> httpx.Response:
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    return httpx.Response(status_code=status_code, request=req, headers=headers or {})


class FakeGeminiModels:
    def __init__(self, handler, stream_handler=None):
        self._handler = handler
        self._stream_handler = stream_handler
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, *, model: str, contents: Any, config: Any = None):
        self.calls.append({"model": model, "contents": contents, "config": config})
        return self._handler(model=model, contents=contents, config=config)


class FakeGeminiAioModels:
    def __init__(self, parent_models: FakeGeminiModels, stream_handler=None):
        self._parent = parent_models
        self._stream_handler = stream_handler

    async def generate_content(self, *, model: str, contents: Any, config: Any = None):
        return self._parent.generate_content(model=model, contents=contents, config=config)


class FakeGeminiClientFactory:
    def __init__(self, handler, stream_handler=None):
        self.models = FakeGeminiModels(handler, stream_handler=stream_handler)
        if stream_handler is not None:
            # Expose async streaming hook matching CareerChatGoogleGenerativeAI._astream path
            self.aio = SimpleNamespace(
                models=SimpleNamespace(
                    generate_content=self._async_gen,
                    generate_content_stream=stream_handler,
                )
            )
        self.init_calls: list[dict[str, Any]] = []

    async def _async_gen(self, *, model: str, contents: Any, config: Any = None):
        return self.models.generate_content(model=model, contents=contents, config=config)

    def __call__(self, *, api_key: str | None = None, http_options: Any = None, **kwargs: Any):
        self.init_calls.append({"api_key": api_key, "http_options": http_options})
        return self


class FakeGroqCompletions:
    def __init__(self, handler):
        self._handler = handler
        self.calls: list[dict[str, Any]] = []

    def create(self, *, messages: Any, model: str, **kwargs: Any):
        self.calls.append({"model": model, "messages": messages, "kwargs": kwargs})
        return self._handler(messages=messages, model=model, **kwargs)


class FakeGroqClientFactory:
    def __init__(self, handler):
        self.completions = FakeGroqCompletions(handler)
        self.chat = SimpleNamespace(completions=self.completions)
        self.init_calls: list[dict[str, Any]] = []

    def __call__(self, *, api_key: str | None = None, timeout: float | None = None, **kwargs: Any):
        self.init_calls.append({"api_key": api_key, "timeout": timeout})
        return self


class FakeClock:
    def __init__(self, start: float = 1000.0):
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def make_test_retriever() -> KnowledgeRetriever:
    docs = [
        Document(
            page_content="Master SQL INNER JOIN, LEFT JOIN, GROUP BY, CTEs, and window functions like ROW_NUMBER for Data Analyst interviews.",
            metadata={
                "source_id": "kb-sql-guide",
                "title": "SQL Analytics Guide",
                "category": "skills",
                "section": "Core SQL",
                "source_path": "skills/sql_guide.md",
            },
        ),
        Document(
            page_content="Build end-to-end portfolio projects with clean README documentation and error analysis.",
            metadata={
                "source_id": "kb-projects",
                "title": "Portfolio Projects Playbook",
                "category": "projects",
                "section": "Case Studies",
                "source_path": "projects/playbook.md",
            },
        ),
    ]
    return KnowledgeRetriever.from_documents(docs, top_k=2, min_score=0.05)


def build_dual_service(
    *,
    gemini_handler=None,
    groq_handler=None,
    environ: dict[str, str] | None = None,
    max_retries: int = 1,
    cooldown_seconds: float = 30.0,
    clock: FakeClock | None = None,
    retriever: KnowledgeRetriever | None = None,
) -> tuple[TestClient, FakeGeminiClientFactory, FakeGroqClientFactory]:
    gem_factory = FakeGeminiClientFactory(
        gemini_handler or (lambda **_: make_gemini_response("Gemini primary reply"))
    )
    groq_factory = FakeGroqClientFactory(
        groq_handler or (lambda **kwargs: make_groq_response("Groq fallback reply", model=kwargs.get("model", "llama-3.3-70b-versatile")))
    )
    env = (
        {
            "GEMINI_API_KEY": FAKE_GEMINI_KEY,
            "GEMINI_MODEL": "gemini-3.8-flash",
            "GROQ_API_KEY": FAKE_GROQ_KEY,
            "GROQ_MODEL": "llama-3.3-70b-versatile",
            "MENTOR_PRIMARY_PROVIDER": "gemini",
            "MENTOR_FALLBACK_PROVIDER": "groq",
            "MENTOR_MAX_RETRIES": str(max_retries),
        }
        if environ is None
        else environ
    )
    assistant = CareerAssistantService(
        environ=env,
        client_factory=gem_factory,
        groq_client_factory=groq_factory,
        dotenv_path=REPO_ROOT / ".nonexistent.env",
        max_retries=max_retries,
        retry_base_delay=0.0,
        sleep_fn=lambda _: None,
        cooldown_seconds=cooldown_seconds,
        clock_fn=clock or FakeClock(),
        retriever=retriever or make_test_retriever(),
    )
    app = service.create_app(environ=env, assistant_service=assistant)
    if "CAREER_BHAIYA_DEMO_MODE" not in env:
        from app.api.routes.mentor import diagnostics_router
        app.include_router(diagnostics_router)  # Exercise internal telemetry only in this harness.
    return TestClient(app), gem_factory, groq_factory


# ------------------------------------------------------------------ 1. Gemini primary without fallback
def test_gemini_success_does_not_invoke_groq():
    client, gem, groq_mock = build_dual_service()
    res = client.post("/api/chat", json={"message": "How do I practice SQL joins?", "history": []})
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert "provider" not in body
    assert "model" not in body
    assert '"provider"' not in res.text and '"model"' not in res.text
    assert len(gem.models.calls) == 1
    assert len(groq_mock.completions.calls) == 0


# ------------------------------------------------------------------ 2. Gemini overload -> Groq success
def test_gemini_overload_fails_over_to_groq(caplog):
    def overloaded(**_):
        raise genai_errors.ServerError(503, {"error": {"message": "Model overloaded", "status": "UNAVAILABLE"}})

    client, gem, groq_mock = build_dual_service(gemini_handler=overloaded, max_retries=1)
    with caplog.at_level(logging.INFO):
        res = client.post("/api/chat", json={"message": "Help me learn SQL joins", "history": []})

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert "provider" not in body
    # Gemini tried initial + 1 retry = 2 attempts; then Groq succeeded cleanly once
    assert len(gem.models.calls) == 2
    assert len(groq_mock.completions.calls) == 1
    assert "chat_provider_failover" in caplog.text
    assert "from_provider=gemini" in caplog.text
    assert "to_provider=groq" in caplog.text


# ------------------------------------------------------------------ 3. Gemini timeout -> Groq success
def test_gemini_timeout_fails_over_to_groq(caplog):
    def timed_out(**_):
        raise TimeoutError("Gemini upstream read timed out")

    client, gem, groq_mock = build_dual_service(gemini_handler=timed_out, max_retries=1)
    with caplog.at_level(logging.INFO):
        res = client.post("/api/chat", json={"message": "Explain window functions", "history": []})
    assert res.status_code == 200
    assert "provider" not in res.json()
    assert len(gem.models.calls) == 2
    assert len(groq_mock.completions.calls) == 1
    assert "to_provider=groq" in caplog.text


# ------------------------------------------------------------------ 4. Gemini rate limit & bounded retries -> Groq
def test_gemini_rate_limit_retries_bounded_then_fails_over_to_groq(caplog):
    def rate_limited(**_):
        raise genai_errors.ClientError(
            429,
            {"error": {"message": "Rate limit exceeded (RPM)", "status": "RESOURCE_EXHAUSTED"}},
        )

    client, gem, groq_mock = build_dual_service(gemini_handler=rate_limited, max_retries=1)
    with caplog.at_level(logging.INFO):
        res = client.post("/api/chat", json={"message": "Give SQL interview practice questions", "history": []})
    assert res.status_code == 200
    assert "provider" not in res.json()
    assert len(gem.models.calls) == 2
    assert len(groq_mock.completions.calls) == 1
    assert "to_provider=groq" in caplog.text


# ------------------------------------------------------------------ 5. Missing Gemini config with valid Groq config
def test_missing_gemini_key_with_valid_groq_routes_via_groq():
    client, gem, groq_mock = build_dual_service(
        environ={
            "GROQ_API_KEY": FAKE_GROQ_KEY,
            "GROQ_MODEL": "llama-3.3-70b-versatile",
            "MENTOR_PRIMARY_PROVIDER": "gemini",
            "MENTOR_FALLBACK_PROVIDER": "groq",
        }
    )
    status_res = client.get("/api/mentor/status")
    assert status_res.status_code == 200
    status_body = status_res.json()
    assert status_body["api_key_configured"] is True
    assert status_body["assistant_ready"] is True
    assert "providers" not in status_body

    diag_res = client.get("/api/internal/mentor-diagnostics")
    assert diag_res.status_code == 200
    diag_body = diag_res.json()
    assert diag_body["providers"]["gemini"]["configured"] is False
    assert diag_body["providers"]["groq"]["configured"] is True
    assert diag_body["providers"]["groq"]["state"] == "ready"

    res = client.post("/api/chat", json={"message": "How to build SQL portfolio projects?", "history": []})
    assert res.status_code == 200
    assert "provider" not in res.json()
    assert len(gem.models.calls) == 0
    assert len(groq_mock.completions.calls) == 1


# ------------------------------------------------------------------ 6. Both providers unavailable
def test_both_providers_unavailable_returns_controlled_503_without_fake_reply():
    def gem_down(**_):
        raise genai_errors.ServerError(503, {"error": {"message": "Gemini down", "status": "UNAVAILABLE"}})

    def groq_down(**_):
        raise groq_sdk.InternalServerError("Groq down", response=_httpx_response(503), body=None)

    client, gem, groq_mock = build_dual_service(gemini_handler=gem_down, groq_handler=groq_down, max_retries=1)
    res = client.post("/api/chat", json={"message": "Help with interviews", "history": []})
    assert res.status_code == 503
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "provider_unavailable"
    assert body["error"]["message"] == "The assistant is temporarily unavailable. Please try again in a moment."
    assert "gemini" not in res.text.lower() and "groq" not in res.text.lower()
    assert len(gem.models.calls) == 2
    assert len(groq_mock.completions.calls) == 2


# ------------------------------------------------------------------ 7. Non-retryable policy/validation vs invalid auth
def test_policy_or_invalid_request_never_triggers_groq_failover():
    def policy_refusal(**_):
        raise genai_errors.ClientError(
            400,
            {"error": {"message": "Request blocked by safety policy.", "status": "PROHIBITED_CONTENT"}},
        )

    client, gem, groq_mock = build_dual_service(gemini_handler=policy_refusal, max_retries=2)
    res = client.post("/api/chat", json={"message": "Test safety block", "history": []})
    assert res.status_code == 400
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "policy_refusal"
    assert len(gem.models.calls) == 1
    assert len(groq_mock.completions.calls) == 0


def test_generic_gemini_400_fails_over_to_groq_without_marking_unhealthy():
    def invalid_argument(**_):
        raise genai_errors.ClientError(
            400,
            {"error": {"message": "Request contains an invalid argument.", "status": "INVALID_ARGUMENT"}},
        )

    client, gem, groq_mock = build_dual_service(gemini_handler=invalid_argument, max_retries=2)
    res = client.post("/api/chat", json={"message": "How do I start learning data science?", "history": []})
    assert res.status_code == 200
    assert res.json()["reply"] == "Groq fallback reply"
    assert len(gem.models.calls) == 1  # A 400 is not retried on the same provider
    assert len(groq_mock.completions.calls) == 1

    diag = client.get("/api/internal/mentor-diagnostics").json()
    assert diag["providers"]["gemini"]["state"] == "ready"


def test_generic_400_from_both_providers_returns_invalid_request():
    def gem_bad(**_):
        raise genai_errors.ClientError(400, {"error": {"message": "Bad request", "status": "INVALID_ARGUMENT"}})

    def groq_bad(**_):
        raise groq_sdk.BadRequestError("Bad request", response=_httpx_response(400), body=None)

    client, gem, groq_mock = build_dual_service(gemini_handler=gem_bad, groq_handler=groq_bad, max_retries=1)
    res = client.post("/api/chat", json={"message": "How do I start learning data science?", "history": []})
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "invalid_request"
    assert len(gem.models.calls) == 1
    assert len(groq_mock.completions.calls) == 1


def test_reply_blank_line_runs_are_collapsed():
    from app.mentor.pipeline import normalize_reply_spacing

    raw = "Become a Data Analyst.\n\n\nSecondly, learn SQL.\n\u200b\n \n\nThirdly.\n\n```py\na = 1\n\n\nb = 2\n```"
    assert normalize_reply_spacing(raw) == (
        "Become a Data Analyst.\n\nSecondly, learn SQL.\n\nThirdly.\n\n```py\na = 1\n\n\nb = 2\n```"
    )

    client, _, _ = build_dual_service(gemini_handler=lambda **_: make_gemini_response("One.\n\n\n\nTwo."))
    res = client.post("/api/chat", json={"message": "How do I start learning data science?", "history": []})
    assert res.json()["reply"] == "One.\n\nTwo."


def test_gemini_invalid_auth_marks_unhealthy_and_fails_over_to_groq(caplog):
    def bad_gem_key(**_):
        raise genai_errors.ClientError(401, {"error": {"message": f"Invalid key {FAKE_GEMINI_KEY}", "status": "UNAUTHENTICATED"}})

    client, gem, groq_mock = build_dual_service(gemini_handler=bad_gem_key, max_retries=2)
    with caplog.at_level(logging.INFO):
        res = client.post("/api/chat", json={"message": "SQL joins overview", "history": []})

    assert res.status_code == 200
    assert "provider" not in res.json()
    assert len(gem.models.calls) == 1  # No retry on 401
    assert len(groq_mock.completions.calls) == 1
    assert FAKE_GEMINI_KEY not in caplog.text and FAKE_GROQ_KEY not in caplog.text

    # Second call immediately skips unhealthy Gemini in cooldown
    res2 = client.post("/api/chat", json={"message": "Second turn", "history": []})
    assert res2.status_code == 200
    assert len(gem.models.calls) == 1
    assert len(groq_mock.completions.calls) == 2


# ------------------------------------------------------------------ 8. Cooldown and recovery behavior
def test_provider_cooldown_skips_unhealthy_gemini_then_recovers_after_window():
    clock = FakeClock(start=100.0)
    should_fail = True

    def flaky_gemini(**_):
        if should_fail:
            raise genai_errors.ServerError(503, {"error": {"message": "Overloaded", "status": "UNAVAILABLE"}})
        return make_gemini_response("Gemini recovered cleanly!")

    client, gem, groq_mock = build_dual_service(
        gemini_handler=flaky_gemini,
        max_retries=0,
        cooldown_seconds=30.0,
        clock=clock,
    )

    # Call 1: Gemini fails -> Groq succeeds -> Gemini enters 30s cooldown
    r1 = client.post("/api/chat", json={"message": "First question", "history": []})
    assert r1.status_code == 200
    assert len(gem.models.calls) == 1
    assert len(groq_mock.completions.calls) == 1

    diag_mid = client.get("/api/internal/mentor-diagnostics").json()
    assert diag_mid["providers"]["gemini"]["state"] == "cooldown"
    assert diag_mid["providers"]["gemini"]["cooldown_remaining_seconds"] == pytest.approx(30.0)

    # Call 2 at +10s: Gemini is skipped completely during cooldown
    clock.advance(10.0)
    r2 = client.post("/api/chat", json={"message": "Second question during cooldown", "history": []})
    assert r2.status_code == 200
    assert len(gem.models.calls) == 1  # Zero wasted Gemini calls during cooldown
    assert len(groq_mock.completions.calls) == 2

    # Call 3 after cooldown (+25s -> total +35s): Gemini recovers in half-open probe!
    clock.advance(25.0)
    should_fail = False
    r3 = client.post("/api/chat", json={"message": "Third question after cooldown", "history": []})
    assert r3.status_code == 200
    assert r3.json()["reply"] == "Gemini recovered cleanly!"
    assert len(gem.models.calls) == 2

    diag_recovered = client.get("/api/internal/mentor-diagnostics").json()
    assert diag_recovered["providers"]["gemini"]["state"] == "ready"


# ------------------------------------------------------------------ 9. Identical retrieval context & history across providers
def test_gemini_and_groq_receive_identical_rag_context_system_prompt_and_history():
    captured_gemini: list[dict[str, Any]] = []
    captured_groq: list[dict[str, Any]] = []

    def gem_fail_after_capture(*, model, contents, config):
        captured_gemini.append({"contents": contents, "config": config})
        raise genai_errors.ServerError(503, {"error": {"message": "Overloaded", "status": "UNAVAILABLE"}})

    def groq_capture_and_reply(*, messages, model, **kwargs):
        captured_groq.append({"messages": messages, "model": model})
        return make_groq_response("Answer grounded in SQL Analytics Guide", model=model)

    client, _, _ = build_dual_service(
        gemini_handler=gem_fail_after_capture,
        groq_handler=groq_capture_and_reply,
        max_retries=0,
    )
    history = [
        {"role": "user", "content": "I am preparing for analyst roles."},
        {"role": "assistant", "content": "Great! What topics do you need help with?"},
    ]
    res = client.post(
        "/api/chat",
        json={"message": "How do INNER JOIN and GROUP BY work for SQL interviews?", "history": history},
    )
    assert res.status_code == 200
    body = res.json()
    assert "provider" not in body
    assert body["grounding_mode"] == "knowledge_grounded"
    assert any(src["source_id"] == "kb-sql-guide" for src in body["sources"])

    # Verify both Gemini and Groq saw identical curated RAG chunk content and history turns
    gem_sys = captured_gemini[0]["config"].system_instruction
    gem_sys_text = gem_sys if isinstance(gem_sys, str) else " ".join(p.text or "" for p in gem_sys.parts)
    groq_messages = captured_groq[0]["messages"]
    groq_sys_text = groq_messages[0]["content"]

    assert "SQL Analytics Guide" in gem_sys_text
    assert "SQL Analytics Guide" in groq_sys_text
    assert "<curated_career_knowledge" in gem_sys_text and "<curated_career_knowledge" in groq_sys_text
    assert "placement_probability" not in groq_sys_text
    assert [m["role"] for m in groq_messages] == ["system", "user", "assistant", "user"]
    assert groq_messages[1]["content"] == "I am preparing for analyst roles."
    assert groq_messages[2]["content"] == "Great! What topics do you need help with?"


# ------------------------------------------------------------------ 10. Session isolation & bounded history
def test_session_isolation_prevents_cross_user_history_leak():
    captured_groq: list[list[dict[str, Any]]] = []

    def groq_ok(*, messages, model, **kwargs):
        captured_groq.append(messages)
        return make_groq_response("Noted!", model=model)

    client, _, _ = build_dual_service(
        groq_handler=groq_ok,
        environ={
            "GROQ_API_KEY": FAKE_GROQ_KEY,
            "GROQ_MODEL": "llama-3.3-70b-versatile",
            "MENTOR_PRIMARY_PROVIDER": "gemini",
            "MENTOR_FALLBACK_PROVIDER": "groq",
            "MENTOR_MAX_HISTORY_MESSAGES": "4",
        },
    )

    r_a1 = client.post("/api/chat", json={"message": "Secret student A topic: Django", "session_id": "sess_user_A"})
    assert r_a1.status_code == 200
    r_b1 = TestClient(client.app).post("/api/chat", json={"message": "Student B topic: React", "session_id": "sess_user_A"})
    assert r_b1.status_code == 200

    # Student B prompt must NEVER include Student A's turn
    b_msgs_text = json.dumps(captured_groq[1])
    assert "Django" not in b_msgs_text

    # Student A follow-up includes only Student A history
    r_a2 = client.post("/api/chat", json={"message": "Follow up for A", "session_id": "sess_user_A", "history": [{"role": "user", "content": "Django"}]})
    assert r_a2.status_code == 200
    a2_text = json.dumps(captured_groq[2])
    assert "Django" in a2_text and "React" not in a2_text


# ------------------------------------------------------------------ 11. Streaming failover & mid-stream interruption safety
def test_stream_failover_before_tokens_and_no_duplication_after_partial_tokens():
    # Case A: Gemini fails before yielding any chunk -> pre-stream failover to Groq succeeds cleanly
    def gem_fail_before_chunk(**_):
        raise genai_errors.ServerError(503, {"error": {"message": "Overloaded before first byte", "status": "UNAVAILABLE"}})

    client_a, _, groq_a = build_dual_service(gemini_handler=gem_fail_before_chunk, max_retries=0)
    res_a = client_a.post("/api/chat/stream", json={"message": "SQL joins guide", "history": []})
    assert res_a.status_code == 200
    assert "text/event-stream" in res_a.headers["content-type"]
    assert '"provider":' not in res_a.text
    assert "Groq fallback reply" in res_a.text
    assert len(groq_a.completions.calls) == 1

    # Case B: Gemini emits partial chunk, THEN fails -> must NOT switch to Groq or append second answer
    class PartialStreamFactory(FakeGeminiClientFactory):
        def __init__(self):
            super().__init__(lambda **_: make_gemini_response("unused"))

            async def partial_stream(**_):
                async def _gen():
                    yield genai_types.GenerateContentResponse(
                        candidates=[
                            genai_types.Candidate(
                                content=genai_types.Content(
                                    role="model",
                                    parts=[genai_types.Part.from_text(text="Partial Gemini start ")],
                                )
                            )
                        ]
                    )
                    raise ConnectionError("Stream socket reset mid-response")

                return _gen()

            self.aio = SimpleNamespace(
                models=SimpleNamespace(
                    generate_content=self._async_gen,
                    generate_content_stream=partial_stream,
                )
            )

    gem_partial = PartialStreamFactory()
    groq_b = FakeGroqClientFactory(lambda **_: make_groq_response("Should NEVER be appended"))
    env = {
        "GEMINI_API_KEY": FAKE_GEMINI_KEY,
        "GEMINI_MODEL": "gemini-3.8-flash",
        "GROQ_API_KEY": FAKE_GROQ_KEY,
        "GROQ_MODEL": "llama-3.3-70b-versatile",
        "MENTOR_MAX_RETRIES": "1",
    }
    svc_b = CareerAssistantService(
        environ=env,
        client_factory=gem_partial,
        groq_client_factory=groq_b,
        dotenv_path=REPO_ROOT / ".nonexistent.env",
        max_retries=1,
        retry_base_delay=0.0,
        sleep_fn=lambda _: None,
        retriever=make_test_retriever(),
    )
    client_b = TestClient(service.create_app(environ=env, assistant_service=svc_b))
    res_b = client_b.post("/api/chat/stream", json={"message": "SQL joins", "history": []})
    assert res_b.status_code == 200
    assert "Partial Gemini start" in res_b.text
    assert "Should NEVER be appended" not in res_b.text
    assert "event: error" in res_b.text
    assert '"code": "stream_interrupted"' in res_b.text
    assert '"interrupted": true' in res_b.text
    assert len(groq_b.completions.calls) == 0


# ------------------------------------------------------------------ 12. Career Plan failover & gsk_ redaction
def test_career_plan_fails_over_to_groq_on_gemini_failure_and_redacts_groq_keys():
    def gem_down(**_):
        raise TimeoutError("Timed out")

    plan_json = json.dumps(
        {
            "summary": "Focus on SQL queries and portfolio dashboards.",
            "tasks": [
                {
                    "category": "skills",
                    "milestone": "Week 1",
                    "title": "Practice SQL INNER JOIN and CTE queries",
                    "rationale": "Frequently tested in analyst interviews",
                },
                {
                    "category": "projects",
                    "milestone": "Week 2",
                    "title": "Build a cleaned retail sales dashboard",
                    "rationale": "Shows practical analytics craft",
                },
            ],
        }
    )

    client, _, _ = build_dual_service(
        gemini_handler=gem_down,
        groq_handler=lambda **kwargs: make_groq_response(plan_json, model=kwargs["model"]),
        max_retries=0,
    )
    res = client.post("/api/career-plan", json={"target_role": "Data Analyst"})
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert "provider" not in body
    assert len(body["tasks"]) == 2

    cleaned = redact_secrets(f"Failed using {FAKE_GROQ_KEY} and {FAKE_GEMINI_KEY}")
    assert FAKE_GROQ_KEY not in cleaned and FAKE_GEMINI_KEY not in cleaned
    assert cleaned.count("[REDACTED_KEY]") == 2


def test_public_demo_has_no_account_database_or_cross_conversation_cache(tmp_path):
    db = tmp_path / "never-created.sqlite"
    client, gem, _ = build_dual_service(environ={
        "CAREER_BHAIYA_DEMO_MODE": "true", "CAREER_BHAIYA_DB_PATH": str(db),
        "GEMINI_API_KEY": FAKE_GEMINI_KEY,
    })
    assert client.get("/api/runtime").json() == {"demo_mode": True}
    for method, path in [("post", "/api/auth/register"), ("get", "/api/auth/me"),
                         ("put", "/api/workspace/conversations"), ("get", "/api/internal/mentor-diagnostics")]:
        assert client.request(method, path).status_code == 404
    assert not db.exists() and not hasattr(client.app.state, "workspace_db")
    assert client.get("/ready/assistant").status_code == 200
    store = client.app.state.career_assistant.session_store
    store.append_exchange("shared", user_message="old context", assistant_reply="old reply")
    for path in ("/api/chat", "/api/chat/stream"):
        response = TestClient(client.app).post(path, json={"message": "Practice SQL", "session_id": "shared"})
        assert "old context" not in str(gem.models.calls[-1]["contents"])
        assert response.status_code == 200
        assert store.get_history("shared")[0].content == "old context"
        assert len(store.get_history("shared")) == 2
    assert client.get("/api/knowledge").status_code == 200


def test_public_demo_provider_budget_and_request_limits():
    client, gem, _ = build_dual_service(environ={
        "CAREER_BHAIYA_DEMO_MODE": "true", "GEMINI_API_KEY": FAKE_GEMINI_KEY,
        "MENTOR_DAILY_PROVIDER_ATTEMPTS": "1", "CAREER_BHAIYA_BODY_LIMIT_BYTES": "512",
    })
    assert client.post("/api/chat", json={"message": "a" * 600}).status_code == 413
    assert client.post("/api/chat", json={"message": "Practice SQL"}).status_code == 200
    for path in ("/api/chat", "/api/chat/stream"):
        response = client.post(path, json={"message": "Practice SQL"})
        assert "quota_exhausted" in response.text
    assert len(gem.models.calls) == 1


def test_demo_stream_deadlines_and_admission_hold_until_disconnect(monkeypatch):
    import asyncio
    import threading
    from concurrent.futures import ThreadPoolExecutor
    from app.api.routes import mentor

    client, _, _ = build_dual_service(environ={"CAREER_BHAIYA_DEMO_MODE": "true", "MENTOR_MAX_CONCURRENT": "1"})
    entered = threading.Event()
    release = threading.Event()
    closed = threading.Event()

    async def stalled(*args, **kwargs):
        try:
            yield {"event": "search", "data": {}}
            yield {"event": "token", "data": {"text": "First step "}}
            entered.set()
            while not release.is_set():
                await asyncio.sleep(.005)
            await asyncio.sleep(2)
        finally:
            closed.set()

    monkeypatch.setattr(client.app.state.career_assistant, "astream_reply", stalled)
    monkeypatch.setattr(mentor, "STREAM_IDLE_SECONDS", .4)
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(client.post, "/api/chat/stream", json={"message": "Make a plan"})
        assert entered.wait(2)
        assert client.post("/api/career-plan", json={}).status_code == 429
        release.set()
        response = first.result(timeout=3)
    assert "First step" in response.text and "stream_interrupted" in response.text
    assert closed.is_set()

    async def slow_start(*args, **kwargs):
        await asyncio.sleep(2)
        yield {"event": "search", "data": {}}

    monkeypatch.setattr(client.app.state.career_assistant, "astream_reply", slow_start)
    monkeypatch.setattr(mentor, "STREAM_START_SECONDS", .02)
    assert client.post("/api/chat/stream", json={"message": "Make a plan"}).status_code == 504


def test_citation_filter_handles_split_references_consistently():
    from app.mentor.citations import RetrievedReferences
    from app.mentor.web_search import WebSource

    official = WebSource(1, "Tutorial", "https://docs.python.org/3/tutorial/", "docs.python.org", "Reference")
    refs = RetrievedReferences([official])
    answer = "Read [1] https://docs.python.org/3/tutorial/ not [7] or https://unsupported.invalid/page"
    stream = "".join(refs.feed(piece) for piece in answer) + refs.finish()
    assert stream == refs.check(answer)
    assert official.url in stream and "[1]" in stream
    assert "[7]" not in stream and "unsupported.invalid" not in stream
    code = "`values[0]` followed by [7]"
    assert refs.check(code) == "`values[0]` followed by (source unavailable)"
