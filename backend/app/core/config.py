"""Centralized configuration and environment-variable resolution.

All filesystem paths resolve explicitly relative to the backend package root
(``backend/`` locally, ``/app/`` inside the serving container), never the current
working directory.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

try:
    from dotenv import dotenv_values
except ImportError:  # pragma: no cover - optional fallback if python-dotenv is absent
    def dotenv_values(*args: Any, **kwargs: Any) -> dict[str, str | None]:
        return {}

from app.core.exceptions import CareerAssistantError

# Resolves to <repo>/backend locally and /app inside the Docker serving image.
BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent

API_VERSION = "2.2.0"

MODELS_DIR_ENV = "PLACEMENT_MODELS_DIR"
STRICT_ENV = "PLACEMENT_STRICT_STARTUP"
FRONTEND_DIR_ENV = "CAREER_BHAIYA_FRONTEND_DIR"

GEMINI_API_KEY_ENV = "GEMINI_API_KEY"
GEMINI_MODEL_ENV = "GEMINI_MODEL"
GEMINI_FALLBACK_MODEL_ENV = "GEMINI_FALLBACK_MODEL"
GEMINI_TIMEOUT_ENV = "GEMINI_TIMEOUT_SECONDS"
GEMINI_MAX_RETRIES_ENV = "GEMINI_MAX_RETRIES"
GEMINI_RETRY_BASE_DELAY_ENV = "GEMINI_RETRY_BASE_DELAY_SECONDS"

GROQ_API_KEY_ENV = "GROQ_API_KEY"
GROQ_MODEL_ENV = "GROQ_MODEL"
GROQ_FALLBACK_MODEL_ENV = "GROQ_FALLBACK_MODEL"

MENTOR_PRIMARY_PROVIDER_ENV = "MENTOR_PRIMARY_PROVIDER"
MENTOR_FALLBACK_PROVIDER_ENV = "MENTOR_FALLBACK_PROVIDER"
MENTOR_REQUEST_TIMEOUT_ENV = "MENTOR_REQUEST_TIMEOUT_SECONDS"
MENTOR_MAX_RETRIES_ENV = "MENTOR_MAX_RETRIES"
MENTOR_RETRY_BASE_DELAY_ENV = "MENTOR_RETRY_BASE_DELAY_SECONDS"
MENTOR_TOTAL_DEADLINE_ENV = "MENTOR_TOTAL_DEADLINE_SECONDS"
MENTOR_CIRCUIT_COOLDOWN_ENV = "MENTOR_CIRCUIT_COOLDOWN_SECONDS"
CHAT_RATE_LIMIT_ENV = "CHAT_RATE_LIMIT_PER_MINUTE"

KNOWLEDGE_DIR_ENV = "CAREER_BHAIYA_KNOWLEDGE_DIR"
MENTOR_INDEX_DIR_ENV = "MENTOR_INDEX_DIR"
MENTOR_EMBEDDING_PROVIDER_ENV = "MENTOR_EMBEDDING_PROVIDER"
MENTOR_EMBEDDING_MODEL_ENV = "MENTOR_EMBEDDING_MODEL"
MENTOR_FASTEMBED_CACHE_ENV = "FASTEMBED_CACHE_PATH"
MENTOR_EMBEDDING_LOCAL_ONLY_ENV = "MENTOR_EMBEDDING_LOCAL_ONLY"
MENTOR_RETRIEVAL_TOP_K_ENV = "MENTOR_RETRIEVAL_TOP_K"
MENTOR_RETRIEVAL_MIN_SCORE_ENV = "MENTOR_RETRIEVAL_MIN_SCORE"
MENTOR_CHUNK_SIZE_ENV = "MENTOR_CHUNK_SIZE"
MENTOR_CHUNK_OVERLAP_ENV = "MENTOR_CHUNK_OVERLAP"
MENTOR_MAX_HISTORY_MESSAGES_ENV = "MENTOR_MAX_HISTORY_MESSAGES"
MENTOR_SESSION_TTL_SECONDS_ENV = "MENTOR_SESSION_TTL_SECONDS"
WORKSPACE_DB_PATH_ENV = "CAREER_BHAIYA_DB_PATH"
WORKSPACE_AUTH_SECRET_ENV = "CAREER_BHAIYA_AUTH_SECRET"

TAVILY_API_KEY_ENV = "TAVILY_API_KEY"
WEB_SEARCH_ENABLED_ENV = "MENTOR_WEB_SEARCH_ENABLED"
WEB_SEARCH_MAX_RESULTS_ENV = "MENTOR_WEB_SEARCH_MAX_RESULTS"
WEB_SEARCH_TIMEOUT_ENV = "MENTOR_WEB_SEARCH_TIMEOUT_SECONDS"
WEB_SEARCH_MAX_EXTRACTS_ENV = "MENTOR_WEB_SEARCH_MAX_EXTRACTS"
WEB_SEARCH_MAX_CHARS_PER_PAGE_ENV = "MENTOR_WEB_SEARCH_MAX_CHARS_PER_PAGE"
WEB_SEARCH_MAX_CONTEXT_CHARS_ENV = "MENTOR_WEB_SEARCH_MAX_CONTEXT_CHARS"

DEFAULT_WEB_SEARCH_MAX_RESULTS = 5
DEFAULT_WEB_SEARCH_TIMEOUT_SECONDS = 8.0
DEFAULT_WEB_SEARCH_MAX_EXTRACTS = 2
DEFAULT_WEB_SEARCH_MAX_CHARS_PER_PAGE = 1200
DEFAULT_WEB_SEARCH_MAX_CONTEXT_CHARS = 3600

ALLOWED_MENTOR_PROVIDERS = frozenset({"gemini", "groq"})
DEFAULT_PRIMARY_PROVIDER = "gemini"
DEFAULT_FALLBACK_PROVIDER = "groq"

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
FALLBACK_GEMINI_MODEL = "gemini-3.5-flash-lite"
SECONDARY_FALLBACK_MODEL = "gemini-2.5-flash"
FALLBACK_GEMINI_MODELS = (DEFAULT_GEMINI_MODEL, FALLBACK_GEMINI_MODEL, SECONDARY_FALLBACK_MODEL)

# Groq production chat models documented at https://console.groq.com/docs/models
# Availability on free-tier accounts depends on the account/organization tier and live model roster.
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
FALLBACK_GROQ_MODEL = "llama-3.1-8b-instant"
RECOMMENDED_GROQ_MODELS = (DEFAULT_GROQ_MODEL, FALLBACK_GROQ_MODEL)

DEFAULT_EMBEDDING_PROVIDER = "fastembed"
DEFAULT_FASTEMBED_MODEL = "BAAI/bge-small-en-v1.5"
DEFAULT_LOCAL_EMBEDDING_MODEL = "local-tfidf-v1"
DEFAULT_GEMINI_EMBEDDING_MODEL = "models/gemini-embedding-001"
ALLOWED_EMBEDDING_PROVIDERS = frozenset({"fastembed", "local", "google_genai"})

DEFAULT_RETRIEVAL_TOP_K = 4
DEFAULT_RETRIEVAL_MIN_SCORE = 0.48
DEFAULT_LOCAL_RETRIEVAL_MIN_SCORE = 0.08
DEFAULT_CHUNK_SIZE = 750
DEFAULT_CHUNK_OVERLAP = 120
DEFAULT_SESSION_HISTORY_LIMIT = 12
DEFAULT_SESSION_TTL_SECONDS = 3600

DEFAULT_TIMEOUT_SECONDS = 20.0
DEFAULT_MAX_RETRIES = 2  # 1 initial attempt + up to 2 retries = 3 bounded attempts total
DEFAULT_RETRY_BASE_DELAY_SECONDS = 0.35
MAX_RETRY_DELAY_SECONDS = 2.0
DEFAULT_TOTAL_DEADLINE_SECONDS = 45.0
DEFAULT_CIRCUIT_COOLDOWN_SECONDS = 30.0
DEFAULT_RATE_LIMIT_PER_MINUTE = 15
MAX_RATE_LIMITER_KEYS = 1024

PLACEHOLDER_KEYS = frozenset({
    "your_gemini_api_key_here",
    "your_groq_api_key_here",
    "your_tavily_api_key_here",
    "your_api_key_here",
    "your-gemini-api-key",
    "your-groq-api-key",
    "your-tavily-api-key",
    "replace_with_your_key",
    "changeme",
    "paste_your_key_here",
})

PLACEHOLDER_MODELS = frozenset({
    "your_supported_free_tier_model",
    "your_model_here",
    "default",
    "auto",
})


def demo_mode(environ: Mapping[str, str] | None = None) -> bool:
    settings = read_merged_env(environ)
    raw = settings.get("CAREER_BHAIYA_DEMO_MODE", "false").strip().lower()
    if raw not in {"true", "false", "1", "0", "yes", "no", "on", "off"}:
        raise ValueError("Invalid CAREER_BHAIYA_DEMO_MODE setting")
    return raw in {"true", "1", "yes", "on"}


def default_models_dir(environ: Mapping[str, str] | None = None) -> Path:
    """Resolve the model artifacts directory from env or ``backend/artifacts``."""
    env = os.environ if environ is None else environ
    override = env.get(MODELS_DIR_ENV)
    if override:
        return Path(override)
    return BACKEND_DIR / "artifacts"


def default_frontend_dist_dir(environ: Mapping[str, str] | None = None) -> Path:
    """Resolve the built Vite SPA directory (works both locally and in Docker)."""
    env = os.environ if environ is None else environ
    override = env.get(FRONTEND_DIR_ENV)
    if override:
        return Path(override)
    in_backend = BACKEND_DIR / "frontend" / "dist"
    if in_backend.is_dir():
        return in_backend
    return REPO_ROOT / "frontend" / "dist"


def default_knowledge_dir(environ: Mapping[str, str] | None = None) -> Path:
    """Resolve the curated career knowledge base directory without relying on CWD."""
    env = os.environ if environ is None else environ
    override = _clean_env_value(env.get(KNOWLEDGE_DIR_ENV, ""))
    if override:
        return Path(override)
    return BACKEND_DIR / "knowledge"


def default_mentor_index_dir(environ: Mapping[str, str] | None = None) -> Path:
    """Resolve the persisted mentor vector index directory."""
    env = os.environ if environ is None else environ
    override = _clean_env_value(env.get(MENTOR_INDEX_DIR_ENV, ""))
    if override:
        return Path(override)
    return BACKEND_DIR / "artifacts" / "mentor_index"


def default_dotenv_path(dotenv_path: Path | None = None) -> Path:
    """Resolve the local ``.env`` file path without relying on CWD."""
    if dotenv_path is not None:
        return dotenv_path
    repo_env = REPO_ROOT / ".env"
    if repo_env.is_file():
        return repo_env
    return BACKEND_DIR / ".env"


def strict_startup(environ: Mapping[str, str] | None = None) -> bool:
    """Return True when invalid/missing artifacts must abort process startup."""
    env = os.environ if environ is None else environ
    return str(env.get(STRICT_ENV, "")).strip().lower() in {"1", "true", "yes", "on"}


def _clean_env_value(raw: str | None) -> str:
    """Strip whitespace and surrounding single/double quotes from an environment value."""
    text = str(raw or "").strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {'"', "'"}:
        text = text[1:-1].strip()
    return text


def read_merged_env(
    environ: Mapping[str, str] | None = None,
    dotenv_path: Path | None = None,
) -> Mapping[str, str]:
    """Read environment variables, merging ``.env`` without mutating ``os.environ``."""
    if environ is not None:
        return environ

    target = default_dotenv_path(dotenv_path)
    merged: dict[str, str] = {}
    for k, v in os.environ.items():
        if v is not None:
            merged[k] = str(v)
    if target.is_file():
        for k, v in dotenv_values(dotenv_path=target).items():
            if k and v is not None and str(v).strip():
                merged.setdefault(k, str(v))
    return merged


def resolve_api_key(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> str:
    """Read and validate GEMINI_API_KEY without ever logging or echoing the secret."""
    return resolve_provider_api_key("gemini", environ=environ, dotenv_path=dotenv_path)


def resolve_groq_api_key(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> str:
    """Read and validate GROQ_API_KEY without ever logging or echoing the secret."""
    return resolve_provider_api_key("groq", environ=environ, dotenv_path=dotenv_path)


def resolve_provider_api_key(
    provider: str,
    environ: Mapping[str, str] | None = None,
    dotenv_path: Path | None = None,
) -> str:
    """Read and validate an LLM provider API key without ever logging or echoing the secret."""
    env_key = GROQ_API_KEY_ENV if provider == "groq" else GEMINI_API_KEY_ENV
    env_map = read_merged_env(environ, dotenv_path)
    raw_key = _clean_env_value(env_map.get(env_key, ""))
    if raw_key.startswith(f"{env_key}="):
        raw_key = _clean_env_value(raw_key.split("=", 1)[1])

    if not raw_key or raw_key.lower() in PLACEHOLDER_KEYS:
        label = "Groq" if provider == "groq" else "Gemini"
        raise CareerAssistantError(
            code="chat_not_configured",
            message=(
                f"The {label} AI provider is not configured yet. Set {env_key} in a local .env file "
                "(copied from .env.example) and restart the server."
            ),
            status_code=503,
            provider=provider,
            stage="configuration",
            retryable=False,
            marks_unhealthy=True,
        )
    return raw_key


def has_provider_api_key(
    provider: str,
    environ: Mapping[str, str] | None = None,
    dotenv_path: Path | None = None,
) -> bool:
    """Return True when the requested provider has a non-placeholder API key configured."""
    try:
        resolve_provider_api_key(provider, environ=environ, dotenv_path=dotenv_path)
        return True
    except CareerAssistantError:
        return False


def _sanitize_model_identifier(raw_model: str, env_key: str, default_value: str) -> str:
    cleaned = _clean_env_value(raw_model)
    if cleaned.startswith(f"{env_key}="):
        cleaned = _clean_env_value(cleaned.split("=", 1)[1])
    if cleaned.startswith("models/"):
        cleaned = cleaned[len("models/"):].strip()
    if (
        not cleaned
        or cleaned.lower() in PLACEHOLDER_MODELS
        or cleaned.startswith(("AIza", "AQ.", "gsk_"))
        or " " in cleaned
    ):
        return default_value
    return cleaned


def resolve_model_name(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> str:
    """Read GEMINI_MODEL from environment variables, defaulting to DEFAULT_GEMINI_MODEL."""
    env_map = read_merged_env(environ, dotenv_path)
    return _sanitize_model_identifier(env_map.get(GEMINI_MODEL_ENV, ""), GEMINI_MODEL_ENV, DEFAULT_GEMINI_MODEL)


def resolve_fallback_model_name(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> str:
    """Read GEMINI_FALLBACK_MODEL from environment variables, defaulting to FALLBACK_GEMINI_MODEL."""
    env_map = read_merged_env(environ, dotenv_path)
    return _sanitize_model_identifier(
        env_map.get(GEMINI_FALLBACK_MODEL_ENV, ""),
        GEMINI_FALLBACK_MODEL_ENV,
        FALLBACK_GEMINI_MODEL,
    )


def resolve_groq_model_name(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> str:
    """Read GROQ_MODEL from environment variables, returning DEFAULT_GROQ_MODEL when unset."""
    env_map = read_merged_env(environ, dotenv_path)
    return _sanitize_model_identifier(env_map.get(GROQ_MODEL_ENV, ""), GROQ_MODEL_ENV, DEFAULT_GROQ_MODEL)


def has_explicit_groq_model(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> bool:
    """Return True if the operator explicitly set a non-placeholder GROQ_MODEL value."""
    env_map = read_merged_env(environ, dotenv_path)
    return _sanitize_model_identifier(env_map.get(GROQ_MODEL_ENV, ""), GROQ_MODEL_ENV, "") != ""


def resolve_groq_fallback_model_name(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> str:
    """Read GROQ_FALLBACK_MODEL from environment variables, defaulting to FALLBACK_GROQ_MODEL."""
    env_map = read_merged_env(environ, dotenv_path)
    return _sanitize_model_identifier(
        env_map.get(GROQ_FALLBACK_MODEL_ENV, ""),
        GROQ_FALLBACK_MODEL_ENV,
        FALLBACK_GROQ_MODEL,
    )


def resolve_primary_provider(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> str:
    """Resolve primary mentor provider ('gemini' by default)."""
    env_map = read_merged_env(environ, dotenv_path)
    raw = _clean_env_value(env_map.get(MENTOR_PRIMARY_PROVIDER_ENV, "")).lower()
    if raw in ALLOWED_MENTOR_PROVIDERS:
        return raw
    return DEFAULT_PRIMARY_PROVIDER


def resolve_fallback_provider(
    environ: Mapping[str, str] | None = None,
    dotenv_path: Path | None = None,
    *,
    primary_provider: str | None = None,
) -> str | None:
    """Resolve fallback mentor provider ('groq' by default; None when disabled)."""
    primary = primary_provider or resolve_primary_provider(environ, dotenv_path)
    env_map = read_merged_env(environ, dotenv_path)
    raw = _clean_env_value(env_map.get(MENTOR_FALLBACK_PROVIDER_ENV, "")).lower()
    if raw in {"none", "off", "disabled", "false"}:
        return None
    if raw in ALLOWED_MENTOR_PROVIDERS:
        return raw if raw != primary else None
    default_fb = "groq" if primary == "gemini" else "gemini"
    return default_fb


def resolve_timeout_seconds(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> float:
    env_map = read_merged_env(environ, dotenv_path)
    raw = _clean_env_value(env_map.get(MENTOR_REQUEST_TIMEOUT_ENV, "")) or _clean_env_value(
        env_map.get(GEMINI_TIMEOUT_ENV, "")
    )
    if not raw:
        return DEFAULT_TIMEOUT_SECONDS
    try:
        val = float(raw)
        return val if 1.0 <= val <= 120.0 else DEFAULT_TIMEOUT_SECONDS
    except ValueError:
        return DEFAULT_TIMEOUT_SECONDS


def resolve_max_retries(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> int:
    env_map = read_merged_env(environ, dotenv_path)
    raw = _clean_env_value(env_map.get(MENTOR_MAX_RETRIES_ENV, "")) or _clean_env_value(
        env_map.get(GEMINI_MAX_RETRIES_ENV, "")
    )
    if not raw:
        return DEFAULT_MAX_RETRIES
    try:
        val = int(raw)
        return val if 0 <= val <= 5 else DEFAULT_MAX_RETRIES
    except ValueError:
        return DEFAULT_MAX_RETRIES


def resolve_retry_base_delay(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> float:
    env_map = read_merged_env(environ, dotenv_path)
    raw = _clean_env_value(env_map.get(MENTOR_RETRY_BASE_DELAY_ENV, "")) or _clean_env_value(
        env_map.get(GEMINI_RETRY_BASE_DELAY_ENV, "")
    )
    if not raw:
        return DEFAULT_RETRY_BASE_DELAY_SECONDS
    try:
        val = float(raw)
        return val if 0.0 <= val <= 5.0 else DEFAULT_RETRY_BASE_DELAY_SECONDS
    except ValueError:
        return DEFAULT_RETRY_BASE_DELAY_SECONDS


def resolve_total_deadline_seconds(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> float:
    env_map = read_merged_env(environ, dotenv_path)
    raw = _clean_env_value(env_map.get(MENTOR_TOTAL_DEADLINE_ENV, ""))
    if not raw:
        return DEFAULT_TOTAL_DEADLINE_SECONDS
    try:
        val = float(raw)
        return val if 3.0 <= val <= 180.0 else DEFAULT_TOTAL_DEADLINE_SECONDS
    except ValueError:
        return DEFAULT_TOTAL_DEADLINE_SECONDS


def resolve_circuit_cooldown_seconds(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> float:
    env_map = read_merged_env(environ, dotenv_path)
    raw = _clean_env_value(env_map.get(MENTOR_CIRCUIT_COOLDOWN_ENV, ""))
    if not raw:
        return DEFAULT_CIRCUIT_COOLDOWN_SECONDS
    try:
        val = float(raw)
        return val if 1.0 <= val <= 600.0 else DEFAULT_CIRCUIT_COOLDOWN_SECONDS
    except ValueError:
        return DEFAULT_CIRCUIT_COOLDOWN_SECONDS


def resolve_rate_limit(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> int:
    env_map = read_merged_env(environ, dotenv_path)
    raw = _clean_env_value(env_map.get(CHAT_RATE_LIMIT_ENV, ""))
    if not raw:
        return DEFAULT_RATE_LIMIT_PER_MINUTE
    try:
        val = int(raw)
        return val if 1 <= val <= 600 else DEFAULT_RATE_LIMIT_PER_MINUTE
    except ValueError:
        return DEFAULT_RATE_LIMIT_PER_MINUTE


def resolve_embedding_provider(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> str:
    env_map = read_merged_env(environ, dotenv_path)
    raw = _clean_env_value(env_map.get(MENTOR_EMBEDDING_PROVIDER_ENV, "")).lower()
    if raw in ALLOWED_EMBEDDING_PROVIDERS:
        return raw
    return DEFAULT_EMBEDDING_PROVIDER


def resolve_embedding_model(
    environ: Mapping[str, str] | None = None,
    dotenv_path: Path | None = None,
    provider: str | None = None,
) -> str:
    env_map = read_merged_env(environ, dotenv_path)
    selected_provider = provider or resolve_embedding_provider(env_map, dotenv_path)
    raw = _clean_env_value(env_map.get(MENTOR_EMBEDDING_MODEL_ENV, ""))
    if raw and not raw.startswith(("AIza", "AQ.")) and " " not in raw:
        return raw
    if selected_provider == "google_genai":
        return DEFAULT_GEMINI_EMBEDDING_MODEL
    if selected_provider == "local":
        return DEFAULT_LOCAL_EMBEDDING_MODEL
    return DEFAULT_FASTEMBED_MODEL


def resolve_fastembed_cache_dir(
    environ: Mapping[str, str] | None = None,
    dotenv_path: Path | None = None,
) -> Path:
    env_map = read_merged_env(environ, dotenv_path)
    override = _clean_env_value(env_map.get(MENTOR_FASTEMBED_CACHE_ENV, ""))
    if override:
        return Path(override)
    in_backend = BACKEND_DIR / "artifacts" / "fastembed_cache"
    if in_backend.is_dir():
        return in_backend
    return Path(tempfile.gettempdir()) / "fastembed_cache"


def resolve_embedding_local_only(
    environ: Mapping[str, str] | None = None,
    dotenv_path: Path | None = None,
) -> bool:
    env_map = read_merged_env(environ, dotenv_path)
    raw = _clean_env_value(env_map.get(MENTOR_EMBEDDING_LOCAL_ONLY_ENV, "")).lower()
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    return False


def default_workspace_db_path(
    environ: Mapping[str, str] | None = None,
    dotenv_path: Path | None = None,
) -> Path:
    env_map = read_merged_env(environ, dotenv_path)
    override = _clean_env_value(env_map.get(WORKSPACE_DB_PATH_ENV, ""))
    if override:
        return Path(override)
    return Path(tempfile.gettempdir()) / "career_bhaiya_workspace.db"


def resolve_auth_secret(
    environ: Mapping[str, str] | None = None,
    dotenv_path: Path | None = None,
) -> str:
    env_map = read_merged_env(environ, dotenv_path)
    override = _clean_env_value(env_map.get(WORKSPACE_AUTH_SECRET_ENV, ""))
    if override and len(override) >= 16 and override.lower() not in PLACEHOLDER_KEYS:
        return override
    return "career-bhaiya-local-dev-session-secret"


def resolve_retrieval_top_k(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> int:
    env_map = read_merged_env(environ, dotenv_path)
    raw = _clean_env_value(env_map.get(MENTOR_RETRIEVAL_TOP_K_ENV, ""))
    if not raw:
        return DEFAULT_RETRIEVAL_TOP_K
    try:
        val = int(raw)
        return val if 0 <= val <= 10 else DEFAULT_RETRIEVAL_TOP_K
    except ValueError:
        return DEFAULT_RETRIEVAL_TOP_K


def resolve_retrieval_min_score(
    environ: Mapping[str, str] | None = None,
    dotenv_path: Path | None = None,
    provider: str | None = None,
) -> float:
    env_map = read_merged_env(environ, dotenv_path)
    selected_provider = provider or resolve_embedding_provider(env_map, dotenv_path)
    default_score = (
        DEFAULT_LOCAL_RETRIEVAL_MIN_SCORE
        if selected_provider == "local"
        else DEFAULT_RETRIEVAL_MIN_SCORE
    )
    raw = _clean_env_value(env_map.get(MENTOR_RETRIEVAL_MIN_SCORE_ENV, ""))
    if not raw:
        return default_score
    try:
        val = float(raw)
        return val if 0.0 <= val <= 1.0 else default_score
    except ValueError:
        return default_score


def resolve_chunk_settings(
    environ: Mapping[str, str] | None = None,
    dotenv_path: Path | None = None,
) -> tuple[int, int]:
    env_map = read_merged_env(environ, dotenv_path)
    size = DEFAULT_CHUNK_SIZE
    overlap = DEFAULT_CHUNK_OVERLAP
    raw_size = _clean_env_value(env_map.get(MENTOR_CHUNK_SIZE_ENV, ""))
    if raw_size:
        try:
            parsed = int(raw_size)
            if 200 <= parsed <= 3000:
                size = parsed
        except ValueError:
            pass
    raw_overlap = _clean_env_value(env_map.get(MENTOR_CHUNK_OVERLAP_ENV, ""))
    if raw_overlap:
        try:
            parsed = int(raw_overlap)
            if 0 <= parsed < size:
                overlap = parsed
        except ValueError:
            pass
    if overlap >= size:
        overlap = max(0, size // 5)
    return size, overlap


def resolve_session_history_limit(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> int:
    env_map = read_merged_env(environ, dotenv_path)
    raw = _clean_env_value(env_map.get(MENTOR_MAX_HISTORY_MESSAGES_ENV, ""))
    if not raw:
        return DEFAULT_SESSION_HISTORY_LIMIT
    try:
        val = int(raw)
        return val if 0 <= val <= 24 else DEFAULT_SESSION_HISTORY_LIMIT
    except ValueError:
        return DEFAULT_SESSION_HISTORY_LIMIT


def resolve_session_ttl_seconds(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> int:
    env_map = read_merged_env(environ, dotenv_path)
    raw = _clean_env_value(env_map.get(MENTOR_SESSION_TTL_SECONDS_ENV, ""))
    if not raw:
        return DEFAULT_SESSION_TTL_SECONDS
    try:
        val = int(raw)
        return val if 60 <= val <= 86400 else DEFAULT_SESSION_TTL_SECONDS
    except ValueError:
        return DEFAULT_SESSION_TTL_SECONDS


def resolve_tavily_api_key(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> str:
    """Resolve server-side Tavily API key or return empty string when unset/placeholder."""
    env_map = read_merged_env(environ, dotenv_path)
    raw = _clean_env_value(env_map.get(TAVILY_API_KEY_ENV, ""))
    if not raw:
        return ""
    if raw.startswith(f"{TAVILY_API_KEY_ENV}="):
        raw = _clean_env_value(raw.split("=", 1)[1])
    lowered = raw.lower()
    if lowered in PLACEHOLDER_KEYS or "your_" in lowered or "replace_with" in lowered:
        return ""
    return raw


def has_tavily_api_key(environ: Mapping[str, str] | None = None, dotenv_path: Path | None = None) -> bool:
    return bool(resolve_tavily_api_key(environ, dotenv_path))


def resolve_web_search_settings(
    environ: Mapping[str, str] | None = None,
    dotenv_path: Path | None = None,
) -> dict[str, Any]:
    """Resolve bounded web-search enablement, result limits, extraction cap, and timeout."""
    env_map = read_merged_env(environ, dotenv_path)
    raw_enabled = _clean_env_value(env_map.get(WEB_SEARCH_ENABLED_ENV, "")).lower()
    enabled = raw_enabled not in {"0", "false", "no", "off"}

    def _int_bound(env_name: str, default: int, lo: int, hi: int) -> int:
        raw_val = _clean_env_value(env_map.get(env_name, ""))
        if not raw_val:
            return default
        try:
            parsed = int(raw_val)
            return parsed if lo <= parsed <= hi else default
        except ValueError:
            return default

    raw_timeout = _clean_env_value(env_map.get(WEB_SEARCH_TIMEOUT_ENV, ""))
    timeout_s = DEFAULT_WEB_SEARCH_TIMEOUT_SECONDS
    if raw_timeout:
        try:
            parsed_t = float(raw_timeout)
            if 1.0 <= parsed_t <= 25.0:
                timeout_s = parsed_t
        except ValueError:
            pass

    return {
        "enabled": enabled,
        "max_results": _int_bound(WEB_SEARCH_MAX_RESULTS_ENV, DEFAULT_WEB_SEARCH_MAX_RESULTS, 1, 8),
        "max_extracts": _int_bound(WEB_SEARCH_MAX_EXTRACTS_ENV, DEFAULT_WEB_SEARCH_MAX_EXTRACTS, 0, 3),
        "max_chars_per_page": _int_bound(WEB_SEARCH_MAX_CHARS_PER_PAGE_ENV, DEFAULT_WEB_SEARCH_MAX_CHARS_PER_PAGE, 300, 3000),
        "max_context_chars": _int_bound(WEB_SEARCH_MAX_CONTEXT_CHARS_ENV, DEFAULT_WEB_SEARCH_MAX_CONTEXT_CHARS, 600, 8000),
        "timeout_seconds": timeout_s,
    }


@dataclass(frozen=True)
class AppSettings:
    """Resolved application configuration injected into FastAPI app state."""

    api_version: str
    artifacts_dir: Path
    frontend_dist_dir: Path
    knowledge_dir: Path
    mentor_index_dir: Path
    workspace_db_path: Path
    strict_startup: bool
    chat_rate_limit_per_minute: int

    @classmethod
    def from_env(
        cls,
        models_dir: Path | str | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> AppSettings:
        resolved_models = Path(models_dir) if models_dir is not None else default_models_dir(environ)
        return cls(
            api_version=API_VERSION,
            artifacts_dir=resolved_models,
            frontend_dist_dir=default_frontend_dist_dir(environ),
            knowledge_dir=default_knowledge_dir(environ),
            mentor_index_dir=default_mentor_index_dir(environ),
            workspace_db_path=default_workspace_db_path(environ),
            strict_startup=strict_startup(environ),
            chat_rate_limit_per_minute=resolve_rate_limit(environ),
        )
