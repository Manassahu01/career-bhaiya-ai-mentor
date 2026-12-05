"""Privacy-safe diagnostic logging utilities and correlation ID helpers."""

from __future__ import annotations

import logging
import re
import uuid

SECRET_TOKEN_PATTERN = re.compile(
    r"(?:AIza[0-9A-Za-z_-]{10,}|AQ\.[0-9A-Za-z._-]{10,}|gsk_[0-9A-Za-z_-]{10,}|tvly-[0-9A-Za-z_-]{8,})"
)


def new_request_id() -> str:
    """Generate a compact correlation ID for safe request tracing."""
    return uuid.uuid4().hex[:12]


def redact_secrets(text: str, extra_secret: str | None = None, extra_secrets: list[str] | tuple[str, ...] = ()) -> str:
    """Scrub any API key patterns from diagnostic strings as defense-in-depth."""
    if not text:
        return ""
    cleaned = SECRET_TOKEN_PATTERN.sub("[REDACTED_KEY]", str(text))
    for candidate in (extra_secret, *extra_secrets):
        if candidate and len(candidate) >= 6:
            cleaned = cleaned.replace(candidate, "[REDACTED_KEY]")
    return cleaned


def get_logger(name: str = "placement") -> logging.Logger:
    """Return a named application logger."""
    return logging.getLogger(name)
