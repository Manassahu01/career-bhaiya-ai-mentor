"""Safely verify configured Gemini & Groq credentials and discover available chat models."""

from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import (  # noqa: E402
    has_provider_api_key,
    resolve_fallback_provider,
    resolve_model_name,
    resolve_primary_provider,
    resolve_provider_api_key,
)
from app.mentor.model_factory import GroqModelFactory  # noqa: E402


def main() -> int:
    primary = resolve_primary_provider()
    fallback = resolve_fallback_provider(primary_provider=primary)
    print(f"Configured routing: primary={primary} -> fallback={fallback or 'none'}")

    gemini_ok = has_provider_api_key("gemini")
    groq_ok = has_provider_api_key("groq")
    print(f"GEMINI_API_KEY configured: {gemini_ok} (primary model: {resolve_model_name()})")
    print(f"GROQ_API_KEY configured:   {groq_ok}")

    if groq_ok:
        try:
            key = resolve_provider_api_key("groq")
            models = GroqModelFactory().discover_chat_models(api_key=key)
            print(f"Active Groq chat models ({len(models)}): {', '.join(models[:10])}")
        except Exception as exc:
            print(f"Groq model discovery check failed: {type(exc).__name__}")
            return 1

    if not gemini_ok and not groq_ok:
        print("No provider keys configured yet. Copy .env.example to .env and set GEMINI_API_KEY and/or GROQ_API_KEY.")
        return 1
    return 0


if __name__ == "__main__":
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    raise SystemExit(main())
