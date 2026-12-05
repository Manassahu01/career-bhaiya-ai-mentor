"""Dual-provider state machine, candidate ordering, and lightweight cooldown circuit breaker."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping

from app.core.config import (
    DEFAULT_CIRCUIT_COOLDOWN_SECONDS,
    DEFAULT_GROQ_MODEL,
    FALLBACK_GROQ_MODEL,
    SECONDARY_FALLBACK_MODEL,
    has_explicit_groq_model,
    has_provider_api_key,
    resolve_circuit_cooldown_seconds,
    resolve_fallback_model_name,
    resolve_fallback_provider,
    resolve_groq_fallback_model_name,
    resolve_groq_model_name,
    resolve_model_name,
    resolve_primary_provider,
    resolve_provider_api_key,
)
from app.core.exceptions import CareerAssistantError


@dataclass
class _ProviderCircuitRecord:
    state: str = "closed"  # closed | open | half_open
    consecutive_failures: int = 0
    open_until: float = 0.0
    last_error_category: str = ""
    last_failure_at: float = 0.0
    last_success_at: float = 0.0


@dataclass(frozen=True)
class ProviderTarget:
    """Resolved provider execution target with ordered candidate model IDs."""

    provider: str
    api_key: str
    models: list[str]
    is_fallback_provider: bool = False
    circuit_state: str = "closed"


@dataclass(frozen=True)
class ProviderPlan:
    """Ordered provider targets and skipped provider notes for one request."""

    targets: list[ProviderTarget]
    skipped: list[tuple[str, str]] = field(default_factory=list)


class ProviderRouter:
    """Thread-safe provider state machine with bounded cooldown circuit breaking."""

    def __init__(
        self,
        *,
        environ: Mapping[str, str] | None = None,
        dotenv_path: Path | None = None,
        cooldown_seconds: float | None = None,
        clock_fn: Callable[[], float] = time.monotonic,
    ):
        self._environ = environ
        self._dotenv_path = dotenv_path
        self._cooldown_override = cooldown_seconds
        self._clock_fn = clock_fn
        self._lock = threading.Lock()
        self._circuits: dict[str, _ProviderCircuitRecord] = {
            "gemini": _ProviderCircuitRecord(),
            "groq": _ProviderCircuitRecord(),
        }

    def cooldown_seconds(self) -> float:
        if self._cooldown_override is not None:
            return max(0.0, float(self._cooldown_override))
        return resolve_circuit_cooldown_seconds(self._environ, self._dotenv_path)

    def _refresh_state_locked(self, provider: str, now: float) -> _ProviderCircuitRecord:
        rec = self._circuits.setdefault(provider, _ProviderCircuitRecord())
        if rec.state == "open" and now >= rec.open_until:
            rec.state = "half_open"
        return rec

    def get_provider_state(self, provider: str) -> tuple[str, float, str]:
        """Return ``(state, cooldown_remaining_seconds, last_error_category)``."""
        now = float(self._clock_fn())
        with self._lock:
            rec = self._refresh_state_locked(provider, now)
            remaining = max(0.0, rec.open_until - now) if rec.state == "open" else 0.0
            return rec.state, round(remaining, 2), rec.last_error_category

    def record_success(self, provider: str) -> None:
        now = float(self._clock_fn())
        with self._lock:
            rec = self._circuits.setdefault(provider, _ProviderCircuitRecord())
            rec.state = "closed"
            rec.consecutive_failures = 0
            rec.open_until = 0.0
            rec.last_error_category = ""
            rec.last_success_at = now

    def record_failure(
        self,
        provider: str,
        error: CareerAssistantError,
        *,
        cooldown_override: float | None = None,
    ) -> str:
        """Record provider failure and return resulting circuit state."""
        if not error.marks_unhealthy:
            return self.get_provider_state(provider)[0]

        now = float(self._clock_fn())
        cooldown = (
            max(0.0, float(cooldown_override))
            if cooldown_override is not None
            else self.cooldown_seconds()
        )
        if error.code in {"invalid_api_key", "quota_exhausted"}:
            cooldown = max(cooldown, DEFAULT_CIRCUIT_COOLDOWN_SECONDS)

        with self._lock:
            rec = self._circuits.setdefault(provider, _ProviderCircuitRecord())
            rec.consecutive_failures += 1
            rec.last_error_category = error.error_category or error.code
            rec.last_failure_at = now
            if cooldown > 0:
                rec.state = "open"
                rec.open_until = now + cooldown
            return rec.state

    def candidate_models_for(self, provider: str) -> list[str]:
        if provider == "groq":
            primary = resolve_groq_model_name(self._environ, self._dotenv_path)
            secondary = resolve_groq_fallback_model_name(self._environ, self._dotenv_path)
            out: list[str] = []
            for model_id in (primary or DEFAULT_GROQ_MODEL, secondary or FALLBACK_GROQ_MODEL):
                if model_id and model_id not in out:
                    out.append(model_id)
            return out

        primary_model = resolve_model_name(self._environ, self._dotenv_path)
        fallback_model = resolve_fallback_model_name(self._environ, self._dotenv_path)
        models: list[str] = []
        for candidate in (primary_model, fallback_model, SECONDARY_FALLBACK_MODEL):
            if candidate and candidate not in models:
                models.append(candidate)
        return models

    def ordered_providers(self) -> tuple[str, str | None]:
        primary = resolve_primary_provider(self._environ, self._dotenv_path)
        fallback = resolve_fallback_provider(self._environ, self._dotenv_path, primary_provider=primary)
        return primary, fallback

    def build_execution_plan(self) -> ProviderPlan:
        """Determine ordered providers and skip unhealthy/cooling-down primaries when an alternative is ready."""
        primary, fallback = self.ordered_providers()
        sequence = [p for p in (primary, fallback) if p]

        configured_targets: list[ProviderTarget] = []
        skipped: list[tuple[str, str]] = []
        now = float(self._clock_fn())

        for idx, provider in enumerate(sequence):
            try:
                api_key = resolve_provider_api_key(provider, self._environ, self._dotenv_path)
            except CareerAssistantError:
                skipped.append((provider, "not_configured"))
                continue

            with self._lock:
                rec = self._refresh_state_locked(provider, now)
                state = rec.state

            configured_targets.append(
                ProviderTarget(
                    provider=provider,
                    api_key=api_key,
                    models=self.candidate_models_for(provider),
                    is_fallback_provider=(idx > 0),
                    circuit_state=state,
                )
            )

        if not configured_targets:
            raise CareerAssistantError(
                code="chat_not_configured",
                message=(
                    "The assistant is temporarily unavailable because AI service configuration is incomplete. "
                    "Please contact the workspace administrator or configure the server environment."
                ),
                status_code=503,
                stage="configuration",
                retryable=False,
                error_category="not_configured",
            )

        healthy_targets = [t for t in configured_targets if t.circuit_state != "open"]
        cooling_targets = [t for t in configured_targets if t.circuit_state == "open"]

        if healthy_targets:
            for cooled in cooling_targets:
                skipped.append((cooled.provider, "cooldown_active"))
            return ProviderPlan(targets=healthy_targets, skipped=skipped)

        # All configured providers are currently open in cooldown: if only auth_invalid/quota_exhausted, probe anyway
        # on retry so recovery is still possible once external credentials/windows change, starting from earliest.
        ordered_recovery = sorted(
            configured_targets,
            key=lambda t: self._circuits.get(t.provider, _ProviderCircuitRecord()).open_until,
        )
        return ProviderPlan(targets=ordered_recovery, skipped=skipped)

    def readiness_summary(self) -> dict[str, Any]:
        """Return non-secret readiness and provider circuit state for ``/api/mentor/status``."""
        primary, fallback = self.ordered_providers()
        provider_map: dict[str, dict[str, Any]] = {}
        any_configured = False
        any_ready = False

        for provider in ("gemini", "groq"):
            configured = has_provider_api_key(provider, self._environ, self._dotenv_path)
            if configured:
                any_configured = True
            circuit_state, cooldown_rem, last_err = self.get_provider_state(provider)
            if not configured:
                status_label = "not_configured"
            elif circuit_state == "open":
                status_label = "cooldown"
            else:
                status_label = "ready"
                any_ready = True

            models = self.candidate_models_for(provider)
            entry: dict[str, Any] = {
                "configured": configured,
                "model": models[0] if models else "",
                "fallback_models": models[1:],
                "state": status_label,
                "cooldown_remaining_seconds": cooldown_rem,
            }
            if provider == "groq":
                entry["model_explicitly_configured"] = has_explicit_groq_model(self._environ, self._dotenv_path)
            if last_err and status_label != "ready":
                entry["last_error_category"] = last_err
            provider_map[provider] = entry

        primary_models = self.candidate_models_for(primary)
        fallback_models = self.candidate_models_for(fallback) if fallback else []
        return {
            "api_key_configured": any_configured,
            "assistant_ready": any_ready or any_configured,
            "primary_provider": primary,
            "fallback_provider": fallback or "",
            "primary_model": primary_models[0] if primary_models else "",
            "fallback_model": (
                resolve_fallback_model_name(self._environ, self._dotenv_path)
                if primary == "gemini"
                else (fallback_models[0] if fallback_models else "")
            ),
            "providers": provider_map,
        }


__all__ = [
    "ProviderPlan",
    "ProviderRouter",
    "ProviderTarget",
]
