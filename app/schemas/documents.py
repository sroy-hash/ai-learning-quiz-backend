"""Documents: Pydantic v2 request and response models. Owner: B2.

Field lists are agreed in days 1-2 and published through the generated OpenAPI file.
"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

DocumentStatus = Literal["uploaded", "processing", "ready", "failed"]


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    course_id: UUID
    topic_id: UUID | None
    filename: str
    mime_type: str
    size_bytes: int
    status: DocumentStatus
    error_message: str | None
    page_count: int | None
    created_at: datetime
    chunk_count: int = 0


class DocumentUploadOut(BaseModel):
    document: DocumentOut
    job_id: UUID


class JobAccepted(BaseModel):
    """202 body for B2 endpoints that queue work. Agree with B3 that it matches the JobOut fields."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    type: str
    status: str
    created_at: datetime


class ChunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    chunk_index: int
    page_number: int | None
    content: str
    token_count: int


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(5, ge=1, le=50)
    mode: Literal["vector", "keyword", "hybrid"] = "hybrid"


class SearchHit(BaseModel):
    chunk_id: UUID
    document_id: UUID
    content: str
    page_number: int | None = None
    chunk_index: int | None = None
    score: float
