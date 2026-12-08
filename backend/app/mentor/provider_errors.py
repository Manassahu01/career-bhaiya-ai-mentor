"""Provider-agnostic failure normalization for Gemini and Groq LangChain integrations."""

from __future__ import annotations

from typing import Mapping

from google.genai import errors as genai_errors
from langchain_google_genai.chat_models import ChatGoogleGenerativeAIError

try:
    import groq as groq_sdk
except ImportError:  # pragma: no cover - installed via requirements.txt
    groq_sdk = None  # type: ignore[assignment]

from app.core.config import DEFAULT_GEMINI_MODEL, MAX_RETRY_DELAY_SECONDS
from app.core.exceptions import CareerAssistantError

RETRYABLE_HTTP_STATUS_CODES = frozenset({408, 429, 500, 502, 503, 504})
NON_RETRYABLE_HTTP_STATUS_CODES = frozenset({400, 401, 403, 404, 422})


def _groq_error_types(*names: str) -> tuple[type[BaseException], ...]:
    if groq_sdk is None:
        return ()
    out: list[type[BaseException]] = []
    for name in names:
        cls = getattr(groq_sdk, name, None)
        if isinstance(cls, type) and issubclass(cls, BaseException):
            out.append(cls)
    return tuple(out)


GROQ_AUTH_ERRORS = _groq_error_types("AuthenticationError", "PermissionDeniedError")
GROQ_RATE_LIMIT_ERRORS = _groq_error_types("RateLimitError")
GROQ_TIMEOUT_ERRORS = _groq_error_types("APITimeoutError")
GROQ_CONNECTION_ERRORS = _groq_error_types("APIConnectionError")
GROQ_BAD_REQUEST_ERRORS = _groq_error_types("BadRequestError", "UnprocessableEntityError")
GROQ_NOT_FOUND_ERRORS = _groq_error_types("NotFoundError")
GROQ_SERVER_ERRORS = _groq_error_types("InternalServerError", "APIStatusError", "APIError", "GroqError")


def unwrap_provider_exception(exc: Exception) -> Exception:
    """Unwrap LangChain wrapper exceptions to inspect the underlying SDK failure."""
    current: Exception = exc
    for _ in range(4):
        cause = getattr(current, "__cause__", None)
        if isinstance(current, ChatGoogleGenerativeAIError) and isinstance(cause, Exception):
            current = cause
            continue
        if type(current).__name__ in {"LangChainException", "OutputParserException"} and isinstance(cause, Exception):
            current = cause
            continue
        break
    return current


def extract_provider_status_code(exc: Exception) -> int | None:
    """Extract numeric HTTP status code from a Gemini or Groq SDK exception if present."""
    base_exc = unwrap_provider_exception(exc)
    for attr in ("code", "status_code"):
        val = getattr(base_exc, attr, None)
        if isinstance(val, int) and 100 <= val <= 599:
            return val
    resp = getattr(base_exc, "response", None)
    if resp is not None:
        val = getattr(resp, "status_code", None)
        if isinstance(val, int) and 100 <= val <= 599:
            return val
    return None


def extract_retry_after_seconds(exc: Exception) -> float | None:
    """Extract Retry-After header or attribute (capped cleanly to bounded latency)."""
    base_exc = unwrap_provider_exception(exc)
    direct = getattr(base_exc, "retry_after", None)
    if isinstance(direct, (int, float)) and direct > 0:
        return min(float(direct), MAX_RETRY_DELAY_SECONDS)

    resp = getattr(base_exc, "response", None)
    headers = getattr(resp, "headers", None) or getattr(base_exc, "headers", None)
    if isinstance(headers, Mapping):
        raw_val = headers.get("Retry-After") or headers.get("retry-after")
        if raw_val is not None:
            try:
                parsed = float(str(raw_val).strip())
                if parsed > 0:
                    return min(parsed, MAX_RETRY_DELAY_SECONDS)
            except ValueError:
                pass
    return None


def _is_auth_message(raw_msg: str, status_label: str, status_code: int | None) -> bool:
    if status_code in (401, 403):
        return True
    if any(label in status_label for label in ("API_KEY_INVALID", "UNAUTHENTICATED", "PERMISSION_DENIED")):
        return True
    if any(
        marker in raw_msg
        for marker in (
            "api key not valid",
            "api_key_invalid",
            "invalid api key",
            "invalid_api_key",
            "api key expired",
            "incorrect api key",
            "invalid authentication",
            "unauthorized",
        )
    ):
        return True
    return status_code in (400, 403) and any(tok in raw_msg for tok in ("api key", "credential", "authentication"))


def is_permanent_quota_exhaustion(exc: Exception) -> bool:
    """Return True when the error indicates a daily/hard quota depletion rather than a short burst 429."""
    raw_msg = str(unwrap_provider_exception(exc)).lower()
    return any(
        marker in raw_msg
        for marker in (
            "per_day",
            "per day",
            "daily limit",
            "daily quota",
            "limit: 0",
            "quota_exceeded_per_day",
            "insufficient_quota",
            "billing account",
            "tokens per day",
            "requests per day",
            "tpd",
            "rpd",
        )
    )


POLICY_MESSAGE_MARKERS = ("policy", "safety", "content_filter", "prohibited", "refused", "moderation")
POLICY_STATUS_MARKERS = ("SAFETY", "PROHIBITED_CONTENT", "RECITATION")


def is_policy_refusal_exception(exc: Exception) -> bool:
    """Return True only for genuine safety/policy refusals or our own input validation rejections.

    Generic provider ``400``/``INVALID_ARGUMENT`` responses are deliberately excluded: Gemini returns
    them intermittently for ordinary prompts, and the other provider can usually answer the same request.
    """
    if isinstance(exc, CareerAssistantError):
        return exc.code in {"invalid_input", "policy_refusal"} or (exc.code == "invalid_request" and not exc.allow_failover)
    base_exc = unwrap_provider_exception(exc)
    status_label = str(getattr(base_exc, "status", "") or "").upper()
    raw_msg = str(base_exc).lower()
    if any(marker in raw_msg for marker in POLICY_MESSAGE_MARKERS):
        return True
    return any(marker in status_label for marker in POLICY_STATUS_MARKERS)


def is_provider_request_rejection(exc: Exception) -> bool:
    """Return True when one provider rejected the request without a policy reason (eligible for failover)."""
    base_exc = unwrap_provider_exception(exc)
    if isinstance(base_exc, CareerAssistantError) or is_policy_refusal_exception(base_exc):
        return False
    if isinstance(base_exc, (ValueError, TypeError)):
        return True

    status_code = extract_provider_status_code(base_exc)
    status_label = str(getattr(base_exc, "status", "") or "").upper()
    raw_msg = str(base_exc).lower()
    return (
        (isinstance(base_exc, GROQ_BAD_REQUEST_ERRORS) or status_code in (400, 422) or "INVALID_ARGUMENT" in status_label)
        and not _is_auth_message(raw_msg, status_label, status_code)
        and not is_model_unavailable_for_fallback(base_exc)
    )


def is_model_unavailable_for_fallback(exc: Exception) -> bool:
    """Return True when the requested model ID is unavailable/decommissioned on that provider."""
    base_exc = unwrap_provider_exception(exc)
    if isinstance(base_exc, GROQ_NOT_FOUND_ERRORS):
        return True
    status_code = extract_provider_status_code(base_exc)
    status_label = str(getattr(base_exc, "status", "") or "").upper()
    raw_msg = str(base_exc).lower()

    if status_code == 404 or "NOT_FOUND" in status_label:
        return True
    return any(
        marker in raw_msg
        for marker in (
            "is not found",
            "model not found",
            "model_not_found",
            "model_decommissioned",
            "decommissioned",
            "no longer available",
            "not supported for generatecontent",
            "unsupported model",
            "does not exist",
        )
    )


def is_retryable_exception(exc: Exception) -> bool:
    """Return True when a provider failure is transient and safe for bounded retry."""
    base_exc = unwrap_provider_exception(exc)
    if isinstance(base_exc, CareerAssistantError):
        return base_exc.retryable
    if isinstance(base_exc, (ValueError, TypeError)):
        return False

    if isinstance(base_exc, GROQ_AUTH_ERRORS + GROQ_BAD_REQUEST_ERRORS + GROQ_NOT_FOUND_ERRORS):
        return False
    if isinstance(base_exc, GROQ_TIMEOUT_ERRORS + GROQ_CONNECTION_ERRORS):
        return True
    if isinstance(base_exc, GROQ_RATE_LIMIT_ERRORS):
        return not is_permanent_quota_exhaustion(base_exc)

    status_code = extract_provider_status_code(base_exc)
    status_label = str(getattr(base_exc, "status", "") or "").upper()
    raw_msg = str(base_exc).lower()
    exc_type_name = type(base_exc).__name__.lower()

    if status_code in NON_RETRYABLE_HTTP_STATUS_CODES:
        return False
    if any(
        label in status_label
        for label in ("INVALID_ARGUMENT", "UNAUTHENTICATED", "PERMISSION_DENIED", "NOT_FOUND", "API_KEY_INVALID")
    ):
        return False
    if _is_auth_message(raw_msg, status_label, status_code):
        return False
    if status_code == 429 and is_permanent_quota_exhaustion(base_exc):
        return False

    if status_code in RETRYABLE_HTTP_STATUS_CODES:
        return True
    if any(label in status_label for label in ("UNAVAILABLE", "INTERNAL", "DEADLINE_EXCEEDED", "RESOURCE_EXHAUSTED")):
        return True

    if isinstance(base_exc, (TimeoutError, ConnectionError, OSError)):
        return True
    if any(token in exc_type_name for token in ("timeout", "connect", "network", "protocol", "readerror", "writeerror")):
        return True

    return False


def classify_provider_exception(
    exc: Exception,
    model_name: str = DEFAULT_GEMINI_MODEL,
    *,
    provider: str = "gemini",
) -> CareerAssistantError:
    """Normalize Gemini or Groq SDK failures into a structured, secret-safe ``CareerAssistantError``."""
    if isinstance(exc, CareerAssistantError):
        return exc

    base_exc = unwrap_provider_exception(exc)
    exc_type_name = type(base_exc).__name__.lower()
    raw_msg = str(base_exc).lower()
    status_code = extract_provider_status_code(base_exc)
    status_label = str(getattr(base_exc, "status", "") or "").upper()

    if (
        isinstance(base_exc, (TimeoutError, *GROQ_TIMEOUT_ERRORS))
        or status_code in (408, 504)
        or "DEADLINE_EXCEEDED" in status_label
        or "timeout" in exc_type_name
        or "deadline" in raw_msg
        or "timed out" in raw_msg
    ):
        return CareerAssistantError(
            code="provider_timeout",
            message="The assistant timed out while generating a response. Please try again with a shorter question.",
            status_code=504,
            provider=provider,
            provider_status=status_code or 504,
            stage="api_communication",
            retryable=True,
            allow_failover=True,
            marks_unhealthy=True,
            error_category="timeout",
        )

    if (
        isinstance(base_exc, GROQ_RATE_LIMIT_ERRORS)
        or status_code == 429
        or "RESOURCE_EXHAUSTED" in status_label
        or "rate limit" in raw_msg
        or "rate_limit" in raw_msg
        or "quota" in raw_msg
    ):
        if is_permanent_quota_exhaustion(base_exc):
            return CareerAssistantError(
                code="quota_exhausted",
                message="The assistant is receiving high demand right now. Please try again in a moment.",
                status_code=429,
                provider=provider,
                provider_status=429,
                stage="api_communication",
                retryable=False,
                allow_failover=True,
                marks_unhealthy=True,
                error_category="quota_exhausted",
            )
        return CareerAssistantError(
            code="rate_limit_exceeded",
            message="The assistant is receiving high demand right now. Please try again in a moment.",
            status_code=429,
            provider=provider,
            provider_status=429,
            stage="api_communication",
            retryable=True,
            allow_failover=True,
            marks_unhealthy=True,
            error_category="rate_limit",
        )

    if isinstance(base_exc, GROQ_AUTH_ERRORS) or _is_auth_message(raw_msg, status_label, status_code):
        return CareerAssistantError(
            code="invalid_api_key",
            message="The assistant is temporarily unavailable. Please try again in a moment.",
            status_code=503,
            provider=provider,
            provider_status=status_code,
            stage="configuration",
            retryable=False,
            allow_failover=True,
            marks_unhealthy=True,
            error_category="auth_invalid",
        )

    if is_model_unavailable_for_fallback(base_exc):
        return CareerAssistantError(
            code="model_not_available",
            message="The assistant is temporarily unavailable. Please try again in a moment.",
            status_code=503,
            provider=provider,
            provider_status=status_code or 404,
            stage="api_communication",
            retryable=False,
            allow_failover=True,
            marks_unhealthy=False,
            error_category="model_not_available",
        )

    if is_policy_refusal_exception(base_exc):
        return CareerAssistantError(
            code="policy_refusal",
            message=(
                "That request could not be processed under safety or content guidelines. "
                "Please rephrase your academic or career question safely."
            ),
            status_code=400,
            provider=provider,
            provider_status=status_code or 400,
            stage="api_communication",
            retryable=False,
            allow_failover=False,
            marks_unhealthy=False,
            error_category="policy_refusal",
        )

    if is_provider_request_rejection(base_exc):
        return CareerAssistantError(
            code="invalid_request",
            message="That request could not be processed right now. Please simplify your question and try again.",
            status_code=400,
            provider=provider,
            provider_status=status_code or 400,
            stage="api_communication",
            retryable=False,
            allow_failover=True,
            marks_unhealthy=False,
            error_category="invalid_request",
        )

    if isinstance(base_exc, (genai_errors.APIError, *GROQ_SERVER_ERRORS)) or status_code is not None:
        is_overload = status_code == 503 or "overload" in raw_msg or "UNAVAILABLE" in status_label
        return CareerAssistantError(
            code="provider_unavailable",
            message="The assistant is temporarily unavailable. Please try again in a moment.",
            status_code=503,
            provider=provider,
            provider_status=status_code,
            stage="api_communication",
            retryable=True,
            allow_failover=True,
            marks_unhealthy=True,
            error_category="overload" if is_overload else "unavailable",
        )

    return CareerAssistantError(
        code="provider_unavailable",
        message="The assistant is temporarily unavailable. Please try again in a moment.",
        status_code=503,
        provider=provider,
        provider_status=None,
        stage="api_communication",
        retryable=True,
        allow_failover=True,
        marks_unhealthy=True,
        error_category="network_error",
    )


def summarize_combined_failure(errors: list[CareerAssistantError]) -> CareerAssistantError:
    """Create a controlled combined user-facing error when all configured providers fail."""
    if not errors:
        return CareerAssistantError(
            code="provider_unavailable",
            message="The assistant is temporarily unavailable. Please try again in a moment.",
            status_code=503,
            stage="api_communication",
            retryable=True,
            error_category="all_providers_unavailable",
        )
    if len(errors) == 1:
        return errors[0]

    # Preserve non-retryable validation/policy rejections directly.
    for err in errors:
        if not err.allow_failover:
            return err

    codes = {e.code for e in errors}
    if codes <= {"provider_timeout"}:
        return CareerAssistantError(
            code="provider_timeout",
            message="The assistant timed out while generating a response. Please try again with a shorter question.",
            status_code=504,
            provider=errors[-1].provider,
            provider_status=504,
            stage="api_communication",
            retryable=True,
            error_category="all_providers_timeout",
        )

    if codes <= {"rate_limit_exceeded", "quota_exhausted"}:
        all_quota = codes == {"quota_exhausted"}
        return CareerAssistantError(
            code="quota_exhausted" if all_quota else "rate_limit_exceeded",
            message="The assistant is receiving high demand right now. Please try again in a moment.",
            status_code=429,
            provider=errors[-1].provider,
            provider_status=429,
            stage="api_communication",
            retryable=not all_quota,
            error_category="all_providers_rate_limited",
        )

    if codes == {"invalid_api_key"}:
        return CareerAssistantError(
            code="invalid_api_key",
            message="The assistant is temporarily unavailable. Please try again in a moment.",
            status_code=503,
            provider=errors[-1].provider,
            provider_status=errors[-1].provider_status,
            stage="configuration",
            retryable=False,
            error_category="all_providers_auth_invalid",
        )

    if codes in ({"model_not_available"}, {"invalid_request"}):
        return errors[-1]

    return CareerAssistantError(
        code="provider_unavailable",
        message="The assistant is temporarily unavailable. Please try again in a moment.",
        status_code=503,
        provider=errors[-1].provider,
        provider_status=errors[-1].provider_status,
        stage="api_communication",
        retryable=any(e.retryable for e in errors),
        error_category="all_providers_unavailable",
    )


__all__ = [
    "NON_RETRYABLE_HTTP_STATUS_CODES",
    "RETRYABLE_HTTP_STATUS_CODES",
    "classify_provider_exception",
    "extract_provider_status_code",
    "extract_retry_after_seconds",
    "is_model_unavailable_for_fallback",
    "is_permanent_quota_exhaustion",
    "is_policy_refusal_exception",
    "is_provider_request_rejection",
    "is_retryable_exception",
    "summarize_combined_failure",
    "unwrap_provider_exception",
]
