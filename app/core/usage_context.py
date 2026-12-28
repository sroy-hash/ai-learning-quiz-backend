"""Who caused the current AI call. Set per request / per job, read when usage is saved."""

from contextvars import ContextVar
from uuid import UUID

usage_user_id: ContextVar[UUID | None] = ContextVar("usage_user_id", default=None)
usage_job_id: ContextVar[UUID | None] = ContextVar("usage_job_id", default=None)
