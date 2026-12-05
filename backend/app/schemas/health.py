"""Pydantic schemas for liveness and readiness probes."""

from __future__ import annotations

from pydantic import BaseModel


class LiveResponse(BaseModel):
    status: str = "alive"
