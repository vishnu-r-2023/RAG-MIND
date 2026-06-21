from datetime import datetime, timezone

from pydantic import BaseModel, Field, field_validator


class UploadResponse(BaseModel):
    document_id: int
    filename: str
    status: str


class DocumentRead(BaseModel):
    id: int
    filename: str
    mime_type: str
    status: str
    created_at: datetime
    pages: int | None = None
    size: int | None = None
    chunk_count: int = 0

    model_config = {"from_attributes": True}

    @field_validator("created_at", mode="before")
    @classmethod
    def ensure_utc(cls, v):
        if isinstance(v, datetime) and v.tzinfo is None:
            return v.replace(tzinfo=timezone.utc)
        return v


class DocumentMetadata(DocumentRead):
    stored_path: str
    snippets: list[str] = []


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=5000)


class SearchResult(BaseModel):
    filename: str
    page: int | None = None
    text: str
    score: float
    document_id: int | None = None


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=5000)
    session_id: str | None = Field(default=None, max_length=64)


class ChatSource(BaseModel):
    filename: str
    page: int | None = None
    text: str
    score: float


class ChatResponse(BaseModel):
    answer: str
    sources: list[ChatSource]
    session_id: str | None = None


class TitleRequest(BaseModel):
    question: str = Field(min_length=1, max_length=5000)


class TitleResponse(BaseModel):
    title: str
