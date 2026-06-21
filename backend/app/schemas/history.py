from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field, field_validator


class ChatHistoryItem(BaseModel):
    id: int
    session_id: str
    question: str
    answer: str
    created_at: datetime

    model_config = {"from_attributes": True}

    @field_validator("created_at", mode="before")
    @classmethod
    def ensure_utc(cls, v):
        if isinstance(v, datetime) and v.tzinfo is None:
            return v.replace(tzinfo=timezone.utc)
        return v


class ChatSessionSummary(BaseModel):
    session_id: str
    title: str
    message_count: int
    updated_at: datetime
    preview: str | None = None

    @field_validator("updated_at", mode="before")
    @classmethod
    def ensure_utc(cls, v):
        if isinstance(v, datetime) and v.tzinfo is None:
            return v.replace(tzinfo=timezone.utc)
        return v


class ChatSessionUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
