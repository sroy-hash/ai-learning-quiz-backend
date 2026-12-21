from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class JobOut(BaseModel):
    id: UUID
    type: str
    status: str
    course_id: UUID | None
    payload: dict
    result: dict | None
    error: str | None
    attempts: int
    max_attempts: int
    run_after: datetime
    created_by: UUID | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
