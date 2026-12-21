from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DocumentResponse(BaseModel):
    id: UUID
    course_id: UUID
    topic_id: UUID | None
    filename: str
    mime_type: str
    size_bytes: int
    storage_path: str
    content_hash: str
    status: str
    error_message: str | None
    page_count: int | None
    chunk_count: int
    uploaded_by: UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int
    page: int
    page_size: int


class DocumentStatusResponse(BaseModel):
    id: UUID
    status: str
    error_message: str | None
    page_count: int | None
    chunk_count: int
    updated_at: datetime
    job_id: UUID | None = None

    model_config = ConfigDict(from_attributes=True)


class DocumentChunkOut(BaseModel):
    chunk_index: int
    page_number: int | None = None
    content: str
    token_count: int


class DocumentUploadOut(BaseModel):
    document: DocumentResponse
    job_id: UUID


class ChunkOut(BaseModel):
    id: UUID
    document_id: UUID
    course_id: UUID
    chunk_index: int
    page_number: int | None
    heading: str | None
    content: str
    token_count: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=50)
    mode: Literal["keyword", "semantic", "hybrid"] = "hybrid"

    @model_validator(mode="after")
    def validate_query(self):
        if not self.query.strip():
            raise ValueError("Search query cannot be blank.")
        return self


class SearchHit(BaseModel):
    chunk_id: UUID
    document_id: UUID
    chunk_index: int
    page_number: int | None
    heading: str | None
    content: str
    score: float
    mode_used: str
