
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    id: UUID
    org_id: UUID
    course_id: UUID
    topic_id: UUID | None
    filename: str
    mime_type: str
    size_bytes: int
    storage_path: str
    status: str
    error_message: str | None
    page_count: int | None
    uploaded_by: UUID | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
