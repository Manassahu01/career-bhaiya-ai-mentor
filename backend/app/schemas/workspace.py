"""Pydantic schemas for student authentication and synced workspace persistence."""

from __future__ import annotations

import re
from typing import Literal

from app.schemas.mentor import SourceReference
from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(default="", max_length=80)

    @field_validator("email", mode="before")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("email must be a string")
        cleaned = value.strip().lower()
        if not EMAIL_PATTERN.fullmatch(cleaned):
            raise ValueError("Please enter a valid email address.")
        return cleaned


class AuthLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=160)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def _clean_email(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("email must be a string")
        return value.strip().lower()


class AuthUserSummary(BaseModel):
    id: str
    email: str
    display_name: str
    created_at: str


class AuthResponse(BaseModel):
    authenticated: bool
    user: AuthUserSummary | None = None
    access_token: str | None = None


class WorkspaceProfilePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    education_level: str = Field(default="", max_length=120)
    target_role: str = Field(default="", max_length=120)
    current_skills: str = Field(default="", max_length=400)
    career_goals: str = Field(default="", max_length=500)
    preferred_learning_style: str = Field(default="", max_length=100)
    include_profile_in_chat: bool = False
    selected_role: Literal["data_analyst", "data_scientist", "ml_engineer", "software_engineer"] = "data_analyst"
    theme: Literal["light", "dark", "system"] = "system"
    updated_at: str = Field(default="", max_length=64)


class RoadmapTaskPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=2, max_length=80)
    source_id: str | None = Field(default=None, max_length=100)
    role: Literal["data_analyst", "data_scientist", "ml_engineer", "software_engineer"] | None = None
    category: Literal["skills", "projects", "interview", "learning"]
    milestone: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=2, max_length=200)
    status: Literal["not_started", "in_progress", "completed"] = "not_started"
    priority: Literal["low", "medium", "high"] = "medium"
    created_at: str = Field(default="", max_length=64)


def _unique_ids(items):
    ids = [item if isinstance(item, str) else item.id for item in items]
    if any(not key.strip() for key in ids) or len({key.strip() for key in ids}) != len(ids):
        raise ValueError("Blank or duplicate workspace ID")
    return items


class RoadmapSyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tasks: list[RoadmapTaskPayload] = Field(default_factory=list, max_length=150)

    _validate_ids = field_validator("tasks")(_unique_ids)


class SavedResourcePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resource_id: str = Field(min_length=2, max_length=100)
    saved_at: str = Field(default="", max_length=64)


class SavedResourcesSyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resource_ids: list[str] = Field(default_factory=list, max_length=150)
    insights: list["SavedInsightPayload"] = Field(default_factory=list, max_length=150)

    _validate_ids = field_validator("resource_ids", "insights")(_unique_ids)


class SavedInsightPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=2, max_length=160)
    category: str = Field(min_length=2, max_length=60)
    item_type: Literal["mentor_reply", "resource", "roadmap_task", "conversation"] = "mentor_reply"
    source_path: str | None = Field(default=None, max_length=300)
    summary: str = Field(max_length=32000)
    updated_at: str = Field(default="", max_length=64)


class WorkspaceConversationMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=80)
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=32000)
    timestamp: int = Field(0, strict=True, ge=0, le=253402300799999)
    sources: list[SourceReference] = Field(default_factory=list, max_length=20)
    web_sources: list[SourceReference] = Field(default_factory=list, max_length=20)
    interrupted: bool = False
    grounding_mode: str | None = Field(default=None, max_length=40)


class WorkspaceConversationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=1, max_length=140)
    session_id: str = Field(min_length=4, max_length=64)
    updated_at: int = Field(0, strict=True, ge=0, le=253402300799999)
    messages: list[WorkspaceConversationMessage] = Field(default_factory=list, max_length=80)

    _validate_ids = field_validator("messages")(_unique_ids)


class ConversationsSyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversations: list[WorkspaceConversationPayload] = Field(default_factory=list, max_length=40)

    _validate_ids = field_validator("conversations")(_unique_ids)


class WorkspaceStateResponse(BaseModel):
    authenticated: bool = True
    profile: WorkspaceProfilePayload
    tasks: list[RoadmapTaskPayload]
    saved_resource_ids: list[str]
    saved_insights: list[SavedInsightPayload]
    conversations: list[WorkspaceConversationPayload]
