"""Mocked automated tests for the Google Gemini-powered Student Support & Career Assistant (/api/chat and placement/career_assistant.py).

Covers all required scenarios without making external network calls or requiring a real API key:
  1. Successful Gemini response (English, Hinglish, multi-turn history, long assistant replies >2000 chars, client reuse).
  2. Expanded Student Support Assistant system instruction (Academic, Career, Personal Development, Student Wellbeing & crisis safety, General Student Questions).
  3. Transient provider error (503, 500, 429, network, timeout) followed by successful retry, including Retry-After header support.
  4. Persistent provider failure (bounded retries stop at max_attempts and return 503).
  5. Rate-limit & quota exhaustion responses (upstream 429, permanent daily quota exhaustion, local sliding-window limiter with expired-bucket eviction).
  6. Invalid request payloads & non-retryable errors (400, 401, 403, 404, 422 never retry).
  7. Malformed chat history (invalid roles, non-objects, extra fields, excessive turns).
  8. Empty message & oversized message validation.
  9. Timeout handling (transient timeout retry recovery & persistent timeout 504).
  10. Correct API error response structure (chat-specific 422 message, X-Request-ID header, security headers, structured error JSON).
  11. Structured diagnostic logging (request_id, model, stage, http_status, error_category, exception_type, duration_ms)
      with strict privacy invariants (no API keys, .env secrets, or chat prompts in logs or responses).
  12. Backward compatibility with all existing placement prediction, health, readiness, and artifact checks.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
from google.genai import types as genai_types

from app import main as service
from app.ml import artifacts as art
from app.core.config import DEFAULT_GEMINI_MODEL, resolve_api_key, resolve_fallback_model_name, resolve_model_name
from app.core.exceptions import CareerAssistantError
from app.core.logging import redact_secrets
from app.schemas.mentor import MAX_HISTORY_MESSAGES, MAX_MESSAGE_LENGTH
from app.services.mentor_service import SYSTEM_INSTRUCTION, CareerAssistantService, validate_and_build_contents
from app.services.rate_limiter import RateLimiter

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
FAKE_API_KEY = "AIzaSyFakeTestKeyForUnitTestsOnly_987654321"
STUDENT = {
    "branch": "CSE",
    "study_hours": 5.5,
    "attendance": 85,
    "sleep_hours": 7,
    "internet_usage": 3,
    "assignments_completed": 8,
    "previous_score": 78,
    "extracurricular": "Yes",
    "exam_score": 82,
}


def make_sdk_response(text: str | None = None) -> genai_types.GenerateContentResponse:
    """Build a valid google.genai.types.GenerateContentResponse without passing extra='forbid' fields."""
    if text is None:
        return genai_types.GenerateContentResponse(candidates=None)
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


class FakeModelsAPI:
    """Controllable mock for `client.models.generate_content`."""

    def __init__(self, handler):
        self._handler = handler
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, *, model: str, contents: Any, config: Any = None):
        self.calls.append({"model": model, "contents": contents, "config": config})
        return self._handler(model=model, contents=contents, config=config)


class FakeGenAIClient:
    """Controllable mock for `google.genai.Client`."""

    def __init__(self, handler):
        self._handler = handler
        self.init_Calls: list[dict[str, Any]] = []
        self.models = FakeModelsAPI(handler)

    def __call__(self, *, api_key: str | None = None, http_options: Any = None, **kwargs: Any):
        self.init_Calls.append({"api_key": api_key, "http_options": http_options, **kwargs})
        return self


def make_test_client(
    handler=None,
    environ: dict[str, str] | None = None,
    dotenv_path: Path | None = None,
    max_retries: int = 2,
    retry_base_delay: float = 0.0,
    sleep_fn=None,
) -> tuple[TestClient, FakeGenAIClient]:
    if handler is None:
        def handler(**_):
            return make_sdk_response(
                "Here is a structured 4-week Data Analyst preparation plan:\n1. SQL fundamentals\n2. Python & pandas\n3. Excel & Power BI\n4. Portfolio projects"
            )
    fake_client = FakeGenAIClient(handler)
    env = {"GEMINI_API_KEY": FAKE_API_KEY, "GEMINI_MODEL": "gemini-3.5-flash-lite"} if environ is None else environ
    assistant = CareerAssistantService(
        environ=env,
        client_factory=fake_client,
        dotenv_path=dotenv_path or (REPO_ROOT / ".nonexistent.env"),
        max_retries=max_retries,
        retry_base_delay=retry_base_delay,
        sleep_fn=sleep_fn or (lambda _: None),
    )
    test_app = service.create_app(environ=env, assistant_service=assistant)
    return TestClient(test_app), fake_client


# ------------------------------------------------------------------ 1. Successful chat response & client reuse
def test_successful_chat_response_and_sdk_invocation():
    client, fake_sdk = make_test_client()
    res = client.post(
        "/api/chat",
        json={
            "message": "How can I prepare for a Data Analyst job?",
            "history": [],
        },
    )
    assert res.status_code == 200
    assert "X-Request-ID" in res.headers
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    body = res.json()
    assert body["success"] is True
    assert "Data Analyst" in body["reply"]
    assert "provider" not in body and "model" not in body

    # Verify SDK was called with expected parameters and timeout
    assert len(fake_sdk.init_Calls) == 1
    assert fake_sdk.init_Calls[0]["api_key"] == FAKE_API_KEY
    assert fake_sdk.init_Calls[0]["http_options"].timeout == 20000

    assert len(fake_sdk.models.calls) == 1
    call = fake_sdk.models.calls[0]
    assert call["model"] == "gemini-3.5-flash-lite"
    assert len(call["contents"]) == 1
    assert call["contents"][0].role == "user"
    assert call["contents"][0].parts[0].text == "How can I prepare for a Data Analyst job?"
    sys_instr = call["config"].system_instruction
    sys_text = (
        sys_instr
        if isinstance(sys_instr, str)
        else " ".join(getattr(p, "text", "") or "" for p in getattr(sys_instr, "parts", []))
    )
    assert "Student Support Assistant" in sys_text


def test_student_support_system_instruction_covers_all_domains_and_safety():
    for phrase in (
        "supportive, knowledgeable, approachable, and thoughtful senior or elder sibling",
        "Academic Support",
        "Career Guidance",
        "Exam Preparation",
        "Personal Growth",
        "Student Wellbeing & Mental Health Support",
        "General Student Questions",
        "Hinglish",
        "Never pretend to be a licensed medical professional",
        "emergency helpline",
    ):
        assert phrase in SYSTEM_INSTRUCTION, f"Missing in SYSTEM_INSTRUCTION: {phrase}"


def test_sdk_client_is_reused_across_multiple_requests():
    client, fake_sdk = make_test_client()
    for i in range(3):
        res = client.post("/api/chat", json={"message": f"Question {i}", "history": []})
        assert res.status_code == 200
    assert len(fake_sdk.models.calls) == 3
    # Client is initialized once and reused across all 3 requests
    assert len(fake_sdk.init_Calls) == 1


def test_multi_turn_history_and_hinglish_support():
    def reply_fn(*, model, contents, config):
        return make_sdk_response(
            "Bilkul! SQL interview ke liye JOINs, GROUP BY, Window Functions (ROW_NUMBER, RANK), aur CTEs zaroor practice karein."
        )

    client, fake_sdk = make_test_client(handler=reply_fn)
    history = [
        {"role": "user", "content": "Mera campus placement next month hai, data analyst role ke liye kya padhu?"},
        {"role": "assistant", "content": "Aap SQL, Python (pandas), aur Excel/Power BI par focus karein."},
    ]
    res = client.post(
        "/api/chat",
        json={
            "message": "SQL me kaunse topics sabse important hain?",
            "history": history,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert "Window Functions" in body["reply"]

    sent_contents = fake_sdk.models.calls[0]["contents"]
    assert len(sent_contents) == 3
    assert [c.role for c in sent_contents] == ["user", "model", "user"]
    assert sent_contents[1].parts[0].text == "Aap SQL, Python (pandas), aur Excel/Power BI par focus karein."
    assert sent_contents[2].parts[0].text == "SQL me kaunse topics sabse important hain?"


def test_long_assistant_reply_in_history_does_not_cause_422_on_next_turn():
    """Verify that a detailed >2000-char assistant reply from Turn 1 does not trigger a 422 on Turn 2."""
    client, fake_sdk = make_test_client()
    long_ai_reply = "Detailed SQL and Python study guide:\n" + ("SELECT * FROM students; " * 140)  # > 3300 chars
    assert len(long_ai_reply) > MAX_MESSAGE_LENGTH

    res = client.post(
        "/api/chat",
        json={
            "message": "Can you give me 3 practice problems on that?",
            "history": [
                {"role": "user", "content": "Explain SQL joins in detail."},
                {"role": "model", "content": long_ai_reply},
            ],
        },
    )
    assert res.status_code == 200
    sent_contents = fake_sdk.models.calls[0]["contents"]
    assert len(sent_contents) == 3
    assert len(sent_contents[1].parts[0].text) == MAX_MESSAGE_LENGTH


def test_configurable_gemini_model_via_environment():
    client, fake_sdk = make_test_client(
        environ={"GEMINI_API_KEY": FAKE_API_KEY, "GEMINI_MODEL": "gemini-3.5-flash-lite", "GEMINI_TIMEOUT_SECONDS": "15"}
    )
    res = client.post("/api/chat", json={"message": "Explain Python OOP with examples.", "history": []})
    assert res.status_code == 200
    assert "model" not in res.json()
    assert fake_sdk.models.calls[0]["model"] == "gemini-3.5-flash-lite"
    assert fake_sdk.init_Calls[0]["http_options"].timeout == 15000


# ------------------------------------------------------------------ 2. Transient provider errors & bounded retries
@pytest.mark.parametrize("transient_exc", [
    genai_errors.ServerError(503, {"error": {"message": "The model is overloaded.", "status": "UNAVAILABLE"}}),
    genai_errors.ServerError(500, {"error": {"message": "Internal error encountered.", "status": "INTERNAL"}}),
    genai_errors.ServerError(502, {"error": {"message": "Bad gateway.", "status": "UNKNOWN"}}),
    genai_errors.ServerError(504, {"error": {"message": "Deadline exceeded.", "status": "DEADLINE_EXCEEDED"}}),
    genai_errors.ClientError(429, {"error": {"message": "Resource has been exhausted (burst rate limit).", "status": "RESOURCE_EXHAUSTED"}}),
    TimeoutError("Read timed out"),
    ConnectionError("Connection reset by peer"),
])
def test_transient_provider_error_recovers_on_retry(transient_exc):
    attempts = 0
    recorded_sleeps: list[float] = []

    def flaky_handler(**_):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise transient_exc
        return make_sdk_response("Recovered on retry attempt 2!")

    client, fake_sdk = make_test_client(
        handler=flaky_handler,
        max_retries=2,
        retry_base_delay=0.25,
        sleep_fn=lambda s: recorded_sleeps.append(s),
    )
    res = client.post("/api/chat", json={"message": "Explain SQL joins in simple Hinglish.", "history": []})
    assert res.status_code == 200
    assert res.json()["reply"] == "Recovered on retry attempt 2!"
    assert len(fake_sdk.models.calls) == 2
    assert len(recorded_sleeps) == 1
    assert 0.15 <= recorded_sleeps[0] <= 2.0


def test_retry_respects_retry_after_header():
    recorded_sleeps: list[float] = []
    attempts = 0

    class FakeResponseWithHeaders:
        status_code = 429
        headers = {"Retry-After": "1.25"}

    def rate_limited_once(**_):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            err = genai_errors.ClientError(
                429,
                {"error": {"message": "Too many requests", "status": "RESOURCE_EXHAUSTED"}},
            )
            err.response = FakeResponseWithHeaders()
            raise err
        return make_sdk_response("Succeeded after Retry-After delay!")

    client, fake_sdk = make_test_client(
        handler=rate_limited_once,
        max_retries=2,
        retry_base_delay=0.1,
        sleep_fn=lambda s: recorded_sleeps.append(s),
    )
    res = client.post("/api/chat", json={"message": "Hello", "history": []})
    assert res.status_code == 200
    assert len(fake_sdk.models.calls) == 2
    assert recorded_sleeps == [pytest.approx(1.25, abs=1e-3)]


# ------------------------------------------------------------------ 3. Persistent provider failure
@pytest.mark.parametrize("unavailable_exc", [
    genai_errors.ServerError(503, {"error": {"message": "The model is overloaded.", "status": "UNAVAILABLE"}}),
    genai_errors.ServerError(500, {"error": {"message": "Internal error encountered.", "status": "INTERNAL"}}),
    ConnectionError("DNS lookup failed"),
    OSError("Network unreachable"),
])
def test_persistent_provider_unavailable_stops_at_max_attempts_and_returns_503(unavailable_exc):
    client, fake_sdk = make_test_client(handler=lambda **_: (_ for _ in ()).throw(unavailable_exc), max_retries=2)
    res = client.post("/api/chat", json={"message": "How can I improve my resume as a fresher?", "history": []})
    assert res.status_code == 503
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "provider_unavailable"
    # 1 initial attempt + 2 retries = 3 bounded attempts total
    assert len(fake_sdk.models.calls) == 3


# ------------------------------------------------------------------ 4. Missing & Invalid API key (never retried)
@pytest.mark.parametrize("env_dict", [
    {},
    {"GEMINI_API_KEY": ""},
    {"GEMINI_API_KEY": "   "},
    {"GEMINI_API_KEY": "your_gemini_api_key_here"},
    {"GEMINI_API_KEY": "YOUR_API_KEY_HERE"},
])
def test_missing_or_placeholder_api_key_returns_503_with_clear_message(env_dict):
    client, fake_sdk = make_test_client(environ=env_dict)
    assert client.get("/live").status_code == 200
    assert client.get("/health").status_code == 200
    assert client.post("/predict", json=STUDENT).status_code == 200

    res = client.post("/api/chat", json={"message": "How can I prepare for campus placements?", "history": []})
    assert res.status_code == 503
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "chat_not_configured"
    assert "GEMINI_API_KEY" not in body["error"]["message"]
    assert "temporarily unavailable" in body["error"]["message"].lower()
    assert len(fake_sdk.models.calls) == 0


@pytest.mark.parametrize("error_to_raise", [
    genai_errors.ClientError(400, {"error": {"message": f"API key not valid. Key={FAKE_API_KEY}", "status": "INVALID_ARGUMENT"}}),
    genai_errors.ClientError(401, {"error": {"message": "Request had invalid authentication credentials.", "status": "UNAUTHENTICATED"}}),
    genai_errors.ClientError(403, {"error": {"message": "Permission denied: API_KEY_INVALID", "status": "PERMISSION_DENIED"}}),
])
def test_invalid_api_key_is_never_retried_and_never_leaks_key(error_to_raise):
    def fail_auth(**_):
        raise error_to_raise

    client, fake_sdk = make_test_client(handler=fail_auth, max_retries=2)
    res = client.post("/api/chat", json={"message": "Give me SQL interview questions.", "history": []})
    assert res.status_code == 503
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "invalid_api_key"
    assert FAKE_API_KEY not in res.text
    # Authentication errors (400/401/403) must NOT be retried
    assert len(fake_sdk.models.calls) == 1


# ------------------------------------------------------------------ 5. Rate limit & quota exhaustion
def test_provider_rate_limit_error_returns_429_after_bounded_retries():
    def fail_rate_limit(**_):
        raise genai_errors.ClientError(429, {"error": {"message": "Resource has been exhausted (e.g. check quota).", "status": "RESOURCE_EXHAUSTED"}})

    client, fake_sdk = make_test_client(handler=fail_rate_limit, max_retries=2)
    res = client.post("/api/chat", json={"message": "Suggest projects for a Data Science portfolio.", "history": []})
    assert res.status_code == 429
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "rate_limit_exceeded"
    assert len(fake_sdk.models.calls) == 3


def test_permanent_daily_quota_exhaustion_is_not_retried_and_returns_429():
    def fail_daily_quota(**_):
        raise genai_errors.ClientError(
            429,
            {"error": {"message": "Quota exceeded for quota metric 'GenerateContent requests per day' (limit: 0).", "status": "RESOURCE_EXHAUSTED"}},
        )

    client, fake_sdk = make_test_client(handler=fail_daily_quota, max_retries=2)
    res = client.post("/api/chat", json={"message": "Hello", "history": []})
    assert res.status_code == 429
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "quota_exhausted"
    assert len(fake_sdk.models.calls) == 1


def test_local_rate_limiter_enforces_request_cap():
    client, fake_sdk = make_test_client(
        environ={"GEMINI_API_KEY": FAKE_API_KEY, "CHAT_RATE_LIMIT_PER_MINUTE": "3"}
    )
    for _ in range(3):
        r = client.post("/api/chat", json={"message": "Hello", "history": []})
        assert r.status_code == 200
    fourth = client.post("/api/chat", json={"message": "Hello again", "history": []})
    assert fourth.status_code == 429
    assert fourth.json()["error"]["code"] == "rate_limit_exceeded"
    for path, body in [("/api/chat/stream", {"message": "Hi"}), ("/api/career-plan", {"target_role": "Analyst"})]:
        assert client.post(path, json=body, headers={"X-Forwarded-For": "192.0.2.1"}).status_code == 429
    assert len(fake_sdk.models.calls) == 3


def test_rate_limiter_sliding_window_and_bucket_eviction():
    limiter = RateLimiter(max_requests=2, window_seconds=10.0, max_keys=4)
    assert limiter.allow("ip1", now=100.0) is True
    assert limiter.allow("ip1", now=105.0) is True
    assert limiter.allow("ip1", now=109.0) is False
    assert limiter.allow("ip2", now=109.0) is True
    assert limiter.allow("ip1", now=111.0) is True

    # Expired buckets are evicted when max_keys is exceeded
    for i in range(10):
        assert limiter.allow(f"client_{i}", now=200.0 + i) is True
    assert len(limiter._hits) <= 4


def test_redact_secrets_scrubs_google_keys_and_custom_secrets():
    raw = "Error with key AIzaSyD1234567890abcdefghijklmnop and token my_secret_token_999"
    cleaned = redact_secrets(raw, extra_secret="my_secret_token_999")
    assert "AIzaSy" not in cleaned
    assert "my_secret_token_999" not in cleaned
    assert "[REDACTED_KEY]" in cleaned
    assert cleaned.count("[REDACTED_KEY]") == 2


# ------------------------------------------------------------------ 6. Provider timeout
@pytest.mark.parametrize("timeout_exc", [
    TimeoutError("The read operation timed out"),
    genai_errors.ServerError(504, {"error": {"message": "Deadline exceeded", "status": "DEADLINE_EXCEEDED"}}),
])
def test_provider_timeout_returns_504_after_bounded_retries(timeout_exc):
    def fail_timeout(**_):
        raise timeout_exc

    client, fake_sdk = make_test_client(handler=fail_timeout, max_retries=2)
    res = client.post("/api/chat", json={"message": "Create a study plan for a Data Analyst job.", "history": []})
    assert res.status_code == 504
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "provider_timeout"
    assert len(fake_sdk.models.calls) == 3


# ------------------------------------------------------------------ 7. Empty & oversized input (422 chat-specific message)
@pytest.mark.parametrize("empty_msg", ["", "   ", "\n\t  "])
def test_empty_or_whitespace_message_is_rejected_with_chat_specific_422(empty_msg):
    client, fake_sdk = make_test_client()
    res = client.post("/api/chat", json={"message": empty_msg, "history": []})
    assert res.status_code == 422
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "invalid_input"
    # Must NOT return the placement prediction form's generic 422 message
    assert "One or more inputs are missing or outside the accepted range" not in body["error"]["message"]
    assert "Invalid chat request" in body["error"]["message"]
    assert len(fake_sdk.models.calls) == 0


def test_empty_history_content_is_rejected_with_422():
    client, fake_sdk = make_test_client()
    res = client.post(
        "/api/chat",
        json={"message": "Valid question", "history": [{"role": "user", "content": "   "}]},
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "invalid_input"
    assert len(fake_sdk.models.calls) == 0


def test_oversized_message_and_history_item_are_rejected_with_422():
    client, fake_sdk = make_test_client()
    too_long = "a" * (MAX_MESSAGE_LENGTH + 1)

    res1 = client.post("/api/chat", json={"message": too_long, "history": []})
    assert res1.status_code == 422
    assert res1.json()["error"]["code"] == "invalid_input"
    assert too_long not in res1.text

    res2 = client.post(
        "/api/chat",
        json={"message": "Short question", "history": [{"role": "user", "content": too_long}]},
    )
    assert res2.status_code == 422
    assert res2.json()["error"]["code"] == "invalid_input"
    assert len(fake_sdk.models.calls) == 0


# ------------------------------------------------------------------ 8. Invalid message role & excessive history
@pytest.mark.parametrize("bad_role", ["system", "developer", "tool", "admin", "bot", "", "   ", 123])
def test_invalid_message_role_in_history_is_rejected_with_422(bad_role):
    client, fake_sdk = make_test_client()
    res = client.post(
        "/api/chat",
        json={"message": "Valid question", "history": [{"role": bad_role, "content": "Hello"}]},
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "invalid_input"
    assert len(fake_sdk.models.calls) == 0


def test_excessive_conversation_history_is_rejected_with_422():
    client, fake_sdk = make_test_client()
    excessive_history = [
        {"role": "user" if i % 2 == 0 else "model", "content": f"Turn {i}"}
        for i in range(MAX_HISTORY_MESSAGES + 1)
    ]
    res = client.post("/api/chat", json={"message": "Next question", "history": excessive_history})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "invalid_input"
    assert len(fake_sdk.models.calls) == 0


def test_maximum_allowed_history_size_is_accepted():
    client, fake_sdk = make_test_client()
    max_history = [
        {"role": "user" if i % 2 == 0 else "model", "content": f"Turn {i}"}
        for i in range(MAX_HISTORY_MESSAGES)
    ]
    res = client.post("/api/chat", json={"message": "Next question", "history": max_history})
    assert res.status_code == 200
    assert len(fake_sdk.models.calls[0]["contents"]) == MAX_HISTORY_MESSAGES + 1


# ------------------------------------------------------------------ 9. Malformed request payloads
@pytest.mark.parametrize("bad_payload", [
    {},
    {"history": []},
    {"message": 12345, "history": []},
    {"message": ["not a string"], "history": []},
    {"message": "Hello", "history": "not-a-list"},
    {"message": "Hello", "history": ["not-an-object"]},
    {"message": "Hello", "history": [], "extra_field": "forbidden"},
    {"message": "Hello", "history": [{"role": "user", "content": "Hi", "extra": 1}]},
])
def test_malformed_request_payloads_are_rejected_with_422(bad_payload):
    client, fake_sdk = make_test_client()
    res = client.post("/api/chat", json=bad_payload)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "invalid_input"
    assert len(fake_sdk.models.calls) == 0


def test_non_json_request_body_is_rejected_with_422():
    client, _ = make_test_client()
    res = client.post("/api/chat", content=b"{bad json", headers={"Content-Type": "application/json"})
    assert res.status_code == 422


# ------------------------------------------------------------------ 10. Unexpected provider response
@pytest.mark.parametrize("bad_response", [
    None,
    genai_types.GenerateContentResponse(candidates=None),
    genai_types.GenerateContentResponse(candidates=[]),
    make_sdk_response("   "),
    object(),
])
def test_unexpected_or_empty_provider_response_returns_502(bad_response):
    client, _ = make_test_client(handler=lambda **_: bad_response)
    res = client.post("/api/chat", json={"message": "Explain Python lists.", "history": []})
    assert res.status_code == 502
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "provider_invalid_response"


def test_fallback_candidate_parts_extraction_when_response_text_is_none():
    class CandidatePart:
        text = "Extracted from candidate parts."

    class CandidateContent:
        parts = [CandidatePart()]

    class Candidate:
        content = CandidateContent()

    class CustomResponse:
        text = None
        candidates = [Candidate()]

    client, _ = make_test_client(handler=lambda **_: CustomResponse())
    res = client.post("/api/chat", json={"message": "Hello", "history": []})
    assert res.status_code == 200
    assert res.json()["reply"] == "Extracted from candidate parts."


# ------------------------------------------------------------------ 11. Diagnostic logging, security & privacy checks
def test_diagnostic_logs_contain_required_fields_and_never_leak_secrets_or_prompts(caplog):
    secret_key = "AIzaSySuperSecretKey_NEVER_LOG_OR_RETURN_ME"
    private_msg = "CONFIDENTIAL_STUDENT_MESSAGE_991122"

    def fail_with_key_in_exception(**_):
        raise genai_errors.ServerError(
            503,
            {"error": {"message": f"Upstream failed with key {secret_key}", "status": "UNAVAILABLE"}},
        )

    client_ok, _ = make_test_client(environ={"GEMINI_API_KEY": secret_key, "GEMINI_MODEL": "gemini-3.5-flash-lite"})
    client_fail, _ = make_test_client(
        handler=fail_with_key_in_exception,
        environ={"GEMINI_API_KEY": secret_key, "GEMINI_MODEL": "gemini-3.5-flash-lite"},
        max_retries=1,
    )

    with caplog.at_level(logging.INFO):
        r1 = client_ok.post("/api/chat", json={"message": private_msg, "history": []})
        r2 = client_fail.post("/api/chat", json={"message": private_msg, "history": []})
        r3 = client_ok.post("/api/chat", json={"message": "   ", "history": []})

    assert r1.status_code == 200
    assert r2.status_code == 503
    assert r3.status_code == 422

    # Verify structured diagnostic fields appear in logs
    assert "chat_request_succeeded" in caplog.text
    assert "chat_provider_retry" in caplog.text
    assert "chat_request_failed" in caplog.text
    assert "request_id=" in caplog.text
    assert "model=gemini-3.5-flash-lite" in caplog.text
    assert "http_status=503" in caplog.text
    assert "error_category=provider_unavailable" in caplog.text
    assert "exception_type=ServerError" in caplog.text
    assert "duration_ms=" in caplog.text
    assert "stage=validation" in caplog.text

    # Verify secrets and chat prompts never appear in responses or logs
    assert secret_key not in r1.text
    assert secret_key not in r2.text
    assert secret_key not in caplog.text
    assert private_msg not in caplog.text


def test_dotenv_example_and_gitignore_follow_security_rules():
    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore
    assert "!.env.example" in gitignore

    env_example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    assert "GEMINI_API_KEY=" in env_example
    assert "GROQ_API_KEY=" in env_example
    assert "TAVILY_API_KEY=" in env_example
    assert "GEMINI_MODEL=" in env_example
    assert "AIza" not in env_example
    assert "AQ.Ab" not in env_example
    assert "gsk_" not in env_example
    assert "tvly-" not in env_example


def test_dotenv_file_is_loaded_when_environ_is_not_overridden(tmp_path, monkeypatch):
    dotenv_file = tmp_path / ".env"
    dotenv_file.write_text(f"GEMINI_API_KEY=AIzaFakeDotEnvKey123\nGEMINI_MODEL={DEFAULT_GEMINI_MODEL}\n", encoding="utf-8")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)

    assert resolve_api_key(dotenv_path=dotenv_file) == "AIzaFakeDotEnvKey123"
    assert resolve_model_name(dotenv_path=dotenv_file) == DEFAULT_GEMINI_MODEL


# ------------------------------------------------------------------ 12. Frontend & backward compatibility checks
def test_frontend_includes_career_assistant_ui_and_privacy_notices():
    import re

    html = re.sub(
        r"\s+",
        " ",
        "\n".join(
            p.read_text(encoding="utf-8")
            for p in sorted((REPO_ROOT / "frontend" / "src").rglob("*.tsx")) + sorted((REPO_ROOT / "frontend" / "src").rglob("*.ts"))
        ),
    )
    html = re.sub(r"</?em>", "", html)
    for required in (
        "AI Career Assistant",
        "Explore Careers",
        "Learning Roadmap",
        "Saved Workspace",
        "Your next chapter starts here.",
        "Learn. Build. Become.",
        "How can I prepare for campus placements?",
        "Create a study plan for a Data Analyst job.",
        "Explain Python OOP with examples.",
        "Give me SQL interview questions.",
        "How can I improve my resume as a fresher?",
        "Suggest projects for a Data Science portfolio.",
        "Clear chat",
        "New chat",
        "Academic Help",
        "Career Guidance",
        "Exam Prep",
        "Personal Growth",
        "Student Wellbeing",
        "Educational mentorship only",
        "/api/chat",
    ):
        assert required.lower() in html.lower(), f"Missing in frontend/src: {required}"

    # Verify strict provider privacy: Gemini / Groq provider names never appear in frontend source
    assert "powered by google gemini" not in html.lower()
    assert "groq fallback" not in html.lower()
    assert "#geminibadge" not in html.lower() and "geminibadge" not in html.lower()


def test_existing_prediction_and_artifact_checksums_remain_intact():
    loaded = art.load_artifacts(BACKEND_DIR / "artifacts")
    assert set(loaded.models) == {"full", "early"}
    assert loaded.metadata["artifact_files"] == art.build_manifest(BACKEND_DIR / "artifacts")

    client = TestClient(service.app)
    res = client.post("/predict", json=STUDENT)
    assert res.status_code == 200
    body = res.json()
    assert body["placement_probability"] == pytest.approx(0.9716, abs=1e-4)
    assert [(f["feature"], f["impact_points"]) for f in body["top_factors"][:2]] == [
        ("exam_score", 30.3),
        ("extracurricular", 24.6),
    ]


def test_direct_service_validation_helpers():
    with pytest.raises(ValueError, match="empty"):
        validate_and_build_contents("   ")
    with pytest.raises(ValueError, match="maximum length"):
        validate_and_build_contents("x" * (MAX_MESSAGE_LENGTH + 1))
    with pytest.raises(ValueError, match="Unsupported message role"):
        validate_and_build_contents("Hi", [{"role": "system", "content": "test"}])
    with pytest.raises(CareerAssistantError) as exc_info:
        resolve_api_key({"GEMINI_API_KEY": "your_gemini_api_key_here"})
    assert exc_info.value.code == "chat_not_configured"
    assert resolve_model_name({"GEMINI_MODEL": "AIzaSyAccidentallyPastedKey"}) == DEFAULT_GEMINI_MODEL


def test_default_model_is_gemini_3_8_flash_and_falls_back_to_3_5_flash_lite_on_404():
    assert DEFAULT_GEMINI_MODEL == "gemini-3.8-flash"
    calls = []

    def handler_404_then_ok(*, model, contents, config):
        calls.append(model)
        if model == "gemini-3.8-flash":
            raise genai_errors.ClientError(
                404,
                {"error": {"message": "models/gemini-3.8-flash is not found for API version v1beta", "status": "NOT_FOUND"}},
            )
        return make_sdk_response("Fallback response from gemini-3.5-flash-lite!")

    client, _ = make_test_client(
        handler=handler_404_then_ok,
        environ={"GEMINI_API_KEY": FAKE_API_KEY},
        max_retries=1,
    )
    res = client.post("/api/chat", json={"message": "Explain recursion in Python.", "history": []})
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert "model" not in body
    assert calls == ["gemini-3.8-flash", "gemini-3.5-flash-lite"]


def test_modular_static_assets_and_vite_spa_are_served():
    import subprocess
    import sys

    chk = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "build_frontend.py"), "--check"], capture_output=True, text=True)
    assert chk.returncode == 0, chk.stderr

    assert not (REPO_ROOT / "static" / "js").exists(), "Obsolete vanilla JS directory static/js must be removed"
    assert not (REPO_ROOT / "frontend" / "src" / "runtime").exists(), "Custom react-engine runtime must be removed"

    for css_name in ("tokens.css", "layout.css", "components.css"):
        assert (REPO_ROOT / "frontend" / "src" / "styles" / css_name).is_file()

    dist_dir = REPO_ROOT / "frontend" / "dist"
    if (dist_dir / "index.html").is_file():
        client = TestClient(service.app)
        root_res = client.get("/")
        assert root_res.status_code == 200
        assert '<div id="root"></div>' in root_res.text
        for asset in sorted((dist_dir / "assets").iterdir()):
            r = client.get(f"/assets/{asset.name}")
            assert r.status_code == 200, asset.name


# ------------------------------------------------------------------ 13. Phase 9: GEMINI_FALLBACK_MODEL & Red Retry Box Fix
def test_configurable_gemini_fallback_model_env_is_respected():
    from app.core.config import FALLBACK_GEMINI_MODEL

    assert resolve_fallback_model_name({}) == FALLBACK_GEMINI_MODEL
    assert resolve_fallback_model_name({"GEMINI_FALLBACK_MODEL": "gemini-2.5-flash"}) == "gemini-2.5-flash"
    assert resolve_fallback_model_name({"GEMINI_FALLBACK_MODEL": "models/gemini-3.5-flash-lite"}) == "gemini-3.5-flash-lite"
    assert resolve_fallback_model_name({"GEMINI_FALLBACK_MODEL": "AIzaSyAccidentalSecret"}) == FALLBACK_GEMINI_MODEL


def test_primary_model_falls_back_to_configured_fallback_model_on_not_found(caplog):
    calls = []

    def handler(*, model, contents, config):
        calls.append(model)
        if model == "gemini-3.8-flash":
            raise genai_errors.ClientError(
                404,
                {"error": {"message": "Model gemini-3.8-flash does not exist for this tier", "status": "NOT_FOUND"}},
            )
        return make_sdk_response("Answered by configured fallback model!")

    client, _ = make_test_client(
        handler=handler,
        environ={
            "GEMINI_API_KEY": FAKE_API_KEY,
            "GEMINI_MODEL": "gemini-3.8-flash",
            "GEMINI_FALLBACK_MODEL": "gemini-2.5-flash",
        },
        max_retries=1,
    )
    with caplog.at_level(logging.WARNING):
        res = client.post("/api/chat", json={"message": "Explain BCNF normalization.", "history": []})
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert "model" not in body
    assert calls == ["gemini-3.8-flash", "gemini-2.5-flash"]
    assert "chat_model_fallback" in caplog.text
    assert "from_model=gemini-3.8-flash" in caplog.text
    assert "to_model=gemini-2.5-flash" in caplog.text


def test_rate_limit_and_auth_errors_never_trigger_model_fallback():
    calls = []

    def rate_limit_handler(*, model, contents, config):
        calls.append(model)
        raise genai_errors.ClientError(
            429,
            {"error": {"message": "Resource exhausted (rate limit)", "status": "RESOURCE_EXHAUSTED"}},
        )

    client, _ = make_test_client(
        handler=rate_limit_handler,
        environ={
            "GEMINI_API_KEY": FAKE_API_KEY,
            "GEMINI_MODEL": "gemini-3.8-flash",
            "GEMINI_FALLBACK_MODEL": "gemini-3.5-flash-lite",
        },
        max_retries=1,
    )
    res = client.post("/api/chat", json={"message": "Hello", "history": []})
    assert res.status_code == 429
    # Must retry the same model on transient 429, never switch to fallback model
    assert calls == ["gemini-3.8-flash", "gemini-3.8-flash"]


def test_modular_react_architecture_and_hidden_error_box_fix():
    layout_css = (REPO_ROOT / "frontend" / "src" / "styles" / "layout.css").read_text(encoding="utf-8")
    assert "[hidden]" in layout_css and "display: none !important" in layout_css
    assert ".chat-error-bar[hidden]" in layout_css
    sim_tsx = (REPO_ROOT / "frontend" / "src" / "components" / "predictor" / "PlacementSimulator.tsx").read_text(encoding="utf-8")
    comp_tsx = (REPO_ROOT / "frontend" / "src" / "components" / "mentor" / "ChatComposer.tsx").read_text(encoding="utf-8")
    assert "Demo uses synthetic data. Results are not real-world placement outcomes." in sim_tsx
    assert "AI responses can contain mistakes." in comp_tsx

    for rel in (
        "frontend/package.json",
        "frontend/vite.config.ts",
        "frontend/tsconfig.json",
        "frontend/src/app/App.tsx",
        "frontend/src/pages/WorkspacePage.tsx",
        "frontend/src/components/dashboard/OverviewDashboard.tsx",
        "frontend/src/components/mentor/MentorStudio.tsx",
        "frontend/src/components/explore/ExploreCareersView.tsx",
        "frontend/src/components/saved/SavedWorkspaceView.tsx",
        "frontend/src/components/predictor/PlacementSimulator.tsx",
        "frontend/src/components/roadmap/RoadmapView.tsx",
        "frontend/src/components/resources/ResourcesView.tsx",
        "frontend/src/components/settings/SettingsView.tsx",
        "frontend/src/components/common/MarkdownRenderer.tsx",
        "frontend/src/components/common/Navbar.tsx",
        "frontend/src/components/common/Sidebar.tsx",
    ):
        assert (REPO_ROOT / rel).is_file(), f"Missing React file: {rel}"


def test_multi_step_fallback_from_3_8_flash_to_3_5_flash_lite_to_2_5_flash_on_404(caplog):
    calls = []

    def handler_two_404s_then_ok(*, model, contents, config):
        calls.append(model)
        if model in ("gemini-3.8-flash", "gemini-3.5-flash-lite"):
            raise genai_errors.ClientError(
                404,
                {"error": {"message": f"models/{model} is not found for API version v1beta", "status": "NOT_FOUND"}},
            )
        return make_sdk_response("Answered by secondary fallback gemini-2.5-flash!")

    client, _ = make_test_client(
        handler=handler_two_404s_then_ok,
        environ={
            "GEMINI_API_KEY": FAKE_API_KEY,
            "GEMINI_MODEL": "gemini-3.8-flash",
            "GEMINI_FALLBACK_MODEL": "gemini-3.5-flash-lite",
        },
        max_retries=1,
    )
    with caplog.at_level(logging.WARNING):
        res = client.post("/api/chat", json={"message": "Explain deadlock in OS.", "history": []})
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert "model" not in body
    assert calls == ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"]
    assert "from_model=gemini-3.8-flash to_model=gemini-3.5-flash-lite" in caplog.text
    assert "from_model=gemini-3.5-flash-lite to_model=gemini-2.5-flash" in caplog.text


def test_all_models_returning_404_raises_model_not_available_503():
    calls = []

    def handler_all_404(*, model, contents, config):
        calls.append(model)
        raise genai_errors.ClientError(
            404,
            {"error": {"message": f"models/{model} is not found", "status": "NOT_FOUND"}},
        )

    client, _ = make_test_client(
        handler=handler_all_404,
        environ={
            "GEMINI_API_KEY": FAKE_API_KEY,
            "GEMINI_MODEL": "gemini-3.8-flash",
            "GEMINI_FALLBACK_MODEL": "gemini-3.5-flash-lite",
        },
        max_retries=2,
    )
    res = client.post("/api/chat", json={"message": "Hello", "history": []})
    assert res.status_code == 503
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "model_not_available"
    assert calls == ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"]


def test_build_frontend_check_passes():
    import subprocess
    import sys

    chk = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "build_frontend.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert chk.returncode == 0, chk.stderr
