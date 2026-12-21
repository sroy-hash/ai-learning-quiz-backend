from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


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

    model_config = ConfigDict(from_attributes=True)


class DocumentChunkOut(BaseModel):
    chunk_index: int
    page_number: int | None = None
    content: str
    token_count: int
