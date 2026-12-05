"""Reusable Gemini and Groq LangChain model factories with SDK client reuse and model discovery."""

from __future__ import annotations

import threading
from typing import Any, Callable

import groq as groq_sdk
from google import genai
from google.genai import types as genai_types
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from pydantic import PrivateAttr

from app.core.exceptions import CareerAssistantError
from app.mentor.provider_errors import (
    NON_RETRYABLE_HTTP_STATUS_CODES,
    RETRYABLE_HTTP_STATUS_CODES,
    classify_provider_exception,
    extract_provider_status_code,
    extract_retry_after_seconds,
    is_model_unavailable_for_fallback,
    is_permanent_quota_exhaustion,
    is_policy_refusal_exception,
    is_retryable_exception,
    summarize_combined_failure,
    unwrap_provider_exception,
)


class CandidateFallbackResponseError(RuntimeError):
    """Internal signal raised when raw provider candidates exist only in non-standard mock objects."""

    def __init__(self, text: str):
        super().__init__("fallback_text_extracted")
        self.text = text


def extract_reply_text(response: Any) -> str:
    """Safely extract non-empty text from a Gemini response or raise structured 502."""
    if response is None:
        raise CareerAssistantError(
            code="provider_invalid_response",
            message="The AI assistant returned an empty response. Please try again.",
            status_code=502,
            stage="response_processing",
            retryable=True,
        )

    direct_text = getattr(response, "text", None)
    if isinstance(direct_text, str) and direct_text.strip():
        return direct_text.strip()

    candidates = getattr(response, "candidates", None)
    if isinstance(candidates, list) and candidates:
        first = candidates[0]
        content = getattr(first, "content", None)
        parts = getattr(content, "parts", None)
        if isinstance(parts, list):
            collected = [
                getattr(p, "text", "").strip()
                for p in parts
                if isinstance(getattr(p, "text", None), str) and getattr(p, "text", "").strip()
            ]
            if collected:
                return "\n".join(collected)

    raise CareerAssistantError(
        code="provider_invalid_response",
        message="The AI assistant could not generate a valid reply for that request. Please rephrase and try again.",
        status_code=502,
        stage="response_processing",
        retryable=True,
    )


class CareerChatGoogleGenerativeAI(ChatGoogleGenerativeAI):
    """LangChain ``ChatGoogleGenerativeAI`` preserving an injected/cached ``google.genai.Client``."""

    def __init__(self, *, preconfigured_client: Any = None, **kwargs: Any):
        super().__init__(**kwargs)
        if preconfigured_client is not None:
            self.client = preconfigured_client

    def _convert_response_safely(self, response: Any) -> ChatResult:
        """Convert provider responses using public LangChain ChatResult/ChatGeneration types."""
        if response is None:
            raise CareerAssistantError(
                code="provider_invalid_response",
                message="The AI assistant returned an empty response. Please try again.",
                status_code=502,
                provider="gemini",
                stage="response_processing",
                retryable=True,
            )
        text = extract_reply_text(response)
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=text))])

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if self.client is None:
            raise ValueError("Client not initialized.")
        request = self._prepare_request(
            messages,
            stop=stop,
            tools=kwargs.get("tools"),
            functions=kwargs.get("functions"),
            safety_settings=kwargs.get("safety_settings"),
            tool_config=kwargs.get("tool_config"),
            generation_config=kwargs.get("generation_config"),
            cached_content=kwargs.get("cached_content") or self.cached_content,
            tool_choice=kwargs.get("tool_choice"),
        )
        response = self.client.models.generate_content(**request)
        return self._convert_response_safely(response)

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        if self.client is None:
            raise ValueError("Client not initialized.")
        request = self._prepare_request(
            messages,
            stop=stop,
            tools=kwargs.get("tools"),
            functions=kwargs.get("functions"),
            safety_settings=kwargs.get("safety_settings"),
            tool_config=kwargs.get("tool_config"),
            generation_config=kwargs.get("generation_config"),
            cached_content=kwargs.get("cached_content") or self.cached_content,
            tool_choice=kwargs.get("tool_choice"),
        )
        aio_api = getattr(self.client, "aio", None)
        if aio_api is not None and hasattr(aio_api, "models"):
            response = await aio_api.models.generate_content(**request)
        else:
            response = self.client.models.generate_content(**request)
        return self._convert_response_safely(response)

    async def _astream(self, messages, stop=None, run_manager=None, **kwargs):
        if self.client is None:
            raise ValueError("Client not initialized.")
        aio_api = getattr(self.client, "aio", None)
        aio_models = getattr(aio_api, "models", None) if aio_api is not None else None
        if aio_models is not None and hasattr(aio_models, "generate_content_stream"):
            async for chunk in super()._astream(messages, stop=stop, run_manager=run_manager, **kwargs):
                yield chunk
            return

        # Fallback for mock or non-streaming SDK clients: perform async generate and yield as one chunk.
        result = await self._agenerate(messages, stop=stop, run_manager=run_manager, **kwargs)
        content = result.generations[0].message.content if result.generations else ""
        text = content if isinstance(content, str) else ""
        if text:
            yield ChatGenerationChunk(message=AIMessageChunk(content=text))


class CareerChatGroq(ChatGroq):
    """LangChain ``ChatGroq`` supporting injected/cached Groq SDK clients and safe mock fallback."""

    _has_injected_client: bool = PrivateAttr(default=False)
    _has_injected_async_client: bool = PrivateAttr(default=False)

    def __init__(
        self,
        *,
        preconfigured_client: Any = None,
        preconfigured_async_client: Any = None,
        _injected_mock: bool = False,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self._has_injected_client = bool(_injected_mock or preconfigured_client is not None)
        self._has_injected_async_client = preconfigured_async_client is not None
        if preconfigured_client is not None:
            completions = getattr(getattr(preconfigured_client, "chat", None), "completions", preconfigured_client)
            self.client = completions
        if preconfigured_async_client is not None:
            acompletions = getattr(
                getattr(preconfigured_async_client, "chat", None),
                "completions",
                preconfigured_async_client,
            )
            self.async_client = acompletions
        elif _injected_mock:
            # Never keep a live network AsyncGroq client when a mock client factory was injected.
            self.async_client = None

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        if self._has_injected_client and (
            not self._has_injected_async_client or not hasattr(self.async_client, "create")
        ):
            return self._generate(messages, stop=stop, run_manager=run_manager, **kwargs)
        return await super()._agenerate(messages, stop=stop, run_manager=run_manager, **kwargs)

    async def _astream(self, messages, stop=None, run_manager=None, **kwargs):
        if self.async_client is not None and hasattr(self.async_client, "create"):
            try:
                async for chunk in super()._astream(messages, stop=stop, run_manager=run_manager, **kwargs):
                    yield chunk
                return
            except TypeError:
                if not self._has_injected_client:
                    raise

        result = self._generate(messages, stop=stop, run_manager=run_manager, **kwargs)
        content = result.generations[0].message.content if result.generations else ""
        text = content if isinstance(content, str) else ""
        if text:
            yield ChatGenerationChunk(message=AIMessageChunk(content=text))


class GeminiModelFactory:
    """Thread-safe factory reusing ``google.genai.Client`` and building ``ChatGoogleGenerativeAI`` runnables."""

    def __init__(self, client_factory: Callable[..., Any] | None = None):
        self._client_factory = client_factory or genai.Client
        self._client_lock = threading.Lock()
        self._cached_client: Any = None
        self._cached_client_key: tuple[str, int] | None = None

    def get_or_create_client(self, *, api_key: str, timeout_ms: int) -> Any:
        cache_key = (api_key, int(timeout_ms))
        http_options = genai_types.HttpOptions(timeout=int(timeout_ms))
        with self._client_lock:
            if self._cached_client is not None and self._cached_client_key == cache_key:
                return self._cached_client
            client = self._client_factory(api_key=api_key, http_options=http_options)
            self._cached_client = client
            self._cached_client_key = cache_key
            return client

    def create_chat_model(
        self,
        *,
        model_name: str,
        api_key: str,
        timeout_seconds: float,
        temperature: float = 0.35,
        max_tokens: int = 1536,
    ) -> ChatGoogleGenerativeAI:
        timeout_ms = int(float(timeout_seconds) * 1000)
        sdk_client = self.get_or_create_client(api_key=api_key, timeout_ms=timeout_ms)
        return CareerChatGoogleGenerativeAI(
            model=model_name,
            api_key=api_key,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=float(timeout_seconds),
            max_retries=0,
            preconfigured_client=sdk_client,
        )


def _is_chat_capable_groq_model(model_id: str) -> bool:
    lowered = model_id.strip().lower()
    if not lowered:
        return False
    excluded_tokens = ("whisper", "guard", "tts", "orpheus", "safeguard", "embedding")
    return not any(tok in lowered for tok in excluded_tokens)


class GroqModelFactory:
    """Thread-safe factory reusing Groq SDK clients and building ``langchain_groq.ChatGroq`` runnables."""

    def __init__(
        self,
        client_factory: Callable[..., Any] | None = None,
        async_client_factory: Callable[..., Any] | None = None,
    ):
        self._custom_factory_supplied = client_factory is not None
        self._client_factory = client_factory or groq_sdk.Groq
        self._async_client_factory = async_client_factory or (groq_sdk.AsyncGroq if client_factory is None else None)
        self._lock = threading.Lock()
        self._cached_client: Any = None
        self._cached_async_client: Any = None
        self._cached_key: tuple[str, float] | None = None

    def get_or_create_clients(self, *, api_key: str, timeout_seconds: float) -> tuple[Any, Any]:
        cache_key = (api_key, float(timeout_seconds))
        with self._lock:
            if self._cached_client is not None and self._cached_key == cache_key:
                return self._cached_client, self._cached_async_client
            sync_client = self._client_factory(api_key=api_key, timeout=float(timeout_seconds), max_retries=0)
            async_client = (
                self._async_client_factory(api_key=api_key, timeout=float(timeout_seconds), max_retries=0)
                if self._async_client_factory is not None
                else getattr(sync_client, "aio", None)
            )
            self._cached_client = sync_client
            self._cached_async_client = async_client
            self._cached_key = cache_key
            return sync_client, async_client

    def discover_chat_models(self, *, api_key: str, timeout_seconds: float = 5.0) -> list[str]:
        """Discover active text-chat models available to ``api_key`` via Groq ``models.list()``."""
        client, _ = self.get_or_create_clients(api_key=api_key, timeout_seconds=timeout_seconds)
        models_api = getattr(client, "models", None)
        if models_api is None or not hasattr(models_api, "list"):
            return []
        listing = models_api.list()
        items = getattr(listing, "data", listing) or []
        discovered: list[str] = []
        for item in items:
            model_id = str(getattr(item, "id", None) or (item.get("id") if isinstance(item, dict) else "") or "").strip()
            active = getattr(item, "active", True) if not isinstance(item, dict) else item.get("active", True)
            if active and _is_chat_capable_groq_model(model_id) and model_id not in discovered:
                discovered.append(model_id)
        return discovered

    def create_chat_model(
        self,
        *,
        model_name: str,
        api_key: str,
        timeout_seconds: float,
        temperature: float = 0.35,
        max_tokens: int = 1536,
    ) -> ChatGroq:
        sync_client, async_client = self.get_or_create_clients(api_key=api_key, timeout_seconds=timeout_seconds)
        if not self._custom_factory_supplied:
            # Official ChatGroq managed clients + explicit bounded timeout/zero inner retries.
            sync_completions = getattr(getattr(sync_client, "chat", None), "completions", None)
            async_completions = getattr(getattr(async_client, "chat", None), "completions", None)
            return CareerChatGroq(
                model=model_name,
                api_key=api_key,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=float(timeout_seconds),
                max_retries=0,
                preconfigured_client=sync_completions,
                preconfigured_async_client=async_completions,
            )

        return CareerChatGroq(
            model=model_name,
            api_key=api_key,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=float(timeout_seconds),
            max_retries=0,
            preconfigured_client=sync_client,
            preconfigured_async_client=async_client,
            _injected_mock=True,
        )


class ProviderModelFactory:
    """Unified factory constructing LangChain ``BaseChatModel`` clients for Gemini and Groq."""

    def __init__(
        self,
        *,
        gemini_client_factory: Callable[..., Any] | None = None,
        groq_client_factory: Callable[..., Any] | None = None,
    ):
        self.gemini = GeminiModelFactory(client_factory=gemini_client_factory)
        self.groq = GroqModelFactory(client_factory=groq_client_factory)

    def create_chat_model(
        self,
        *,
        provider: str,
        model_name: str,
        api_key: str,
        timeout_seconds: float,
        temperature: float = 0.35,
        max_tokens: int = 1536,
    ) -> BaseChatModel:
        if provider == "groq":
            return self.groq.create_chat_model(
                model_name=model_name,
                api_key=api_key,
                timeout_seconds=timeout_seconds,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        if provider == "gemini":
            return self.gemini.create_chat_model(
                model_name=model_name,
                api_key=api_key,
                timeout_seconds=timeout_seconds,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        raise CareerAssistantError(
            code="chat_not_configured",
            message=f"Unsupported AI provider '{provider}'. Supported providers: gemini, groq.",
            status_code=503,
            provider=provider,
            stage="configuration",
            retryable=False,
        )

    def discover_groq_models(self, *, api_key: str, timeout_seconds: float = 5.0) -> list[str]:
        return self.groq.discover_chat_models(api_key=api_key, timeout_seconds=timeout_seconds)


__all__ = [
    "CandidateFallbackResponseError",
    "CareerChatGoogleGenerativeAI",
    "CareerChatGroq",
    "GeminiModelFactory",
    "GroqModelFactory",
    "NON_RETRYABLE_HTTP_STATUS_CODES",
    "ProviderModelFactory",
    "RETRYABLE_HTTP_STATUS_CODES",
    "classify_provider_exception",
    "extract_provider_status_code",
    "extract_reply_text",
    "extract_retry_after_seconds",
    "is_model_unavailable_for_fallback",
    "is_permanent_quota_exhaustion",
    "is_policy_refusal_exception",
    "is_retryable_exception",
    "summarize_combined_failure",
    "unwrap_provider_exception",
]
