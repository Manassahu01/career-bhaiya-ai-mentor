"""Domain exceptions for artifact validation and AI Student Mentor communication."""

from __future__ import annotations

from typing import Any

REGENERATE_COMMAND = "python backend/training/train_model.py"
REGENERATE_ACTION = (
    f"Regenerate the artifacts in the pinned environment with `{REGENERATE_COMMAND}` "
    "(see docs/reports/OPERATIONS.md), or restore a matching set of artifact files."
)


class ArtifactError(RuntimeError):
    """Raised when saved model artifacts are missing, corrupt, or incompatible."""

    def __init__(self, code: str, message: str, action: str = REGENERATE_ACTION):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.action = action

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message, "action": self.action}


class CareerAssistantError(RuntimeError):
    """Controlled error raised by the AI Student Mentor service with a safe user-facing message."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 503,
        *,
        provider: str | None = None,
        provider_status: int | None = None,
        stage: str = "api_communication",
        retryable: bool = False,
        allow_failover: bool = True,
        marks_unhealthy: bool = False,
        error_category: str | None = None,
    ):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.status_code = status_code
        self.provider = provider
        self.provider_status = provider_status
        self.stage = stage
        self.retryable = retryable
        self.allow_failover = allow_failover
        self.marks_unhealthy = marks_unhealthy
        self.error_category = error_category or code

    def as_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message}
