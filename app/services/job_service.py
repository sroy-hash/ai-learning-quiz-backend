import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser
from app.core.config import settings
from app.core.errors import not_found
from app.models.job import AIJob
from app.repositories.job_repository import (
    claim_next_queued_job,
    create_job_record,
    find_stuck_jobs,
    get_job_by_id,
)


logger = logging.getLogger(__name__)

VALID_JOB_TYPES = (
    "ingest",
    "quiz_generation",
    "assignment_generation",
    "grading",
    "evaluation",
)

MAX_ERROR_LENGTH = 2000


def _clean_error(message: str | None) -> str:
    if not message or not str(message).strip():
        return "Job failed due to an unexpected error."
    text = str(message).strip()
    if len(text) > MAX_ERROR_LENGTH:
        return text[:MAX_ERROR_LENGTH]
    return text


async def enqueue_job(
    db: AsyncSession,
    job_type: str,
    payload: dict,
    course_id: uuid.UUID | None = None,
    created_by: uuid.UUID | None = None,
    max_attempts: int = 3,
    commit: bool = True,
) -> AIJob:
    if job_type not in VALID_JOB_TYPES:
        raise ValueError(f"Unsupported job type: {job_type}")

    job = await create_job_record(
        db=db,
        job_type=job_type,
        payload=payload,
        course_id=course_id,
        created_by=created_by,
        max_attempts=max_attempts,
    )
    if commit:
        await db.commit()
        await db.refresh(job)
    return job


async def get_job_for_user(
    db: AsyncSession,
    job_id: uuid.UUID,
    current_user: CurrentUser,
) -> AIJob:
    job = await get_job_by_id(db, job_id)
    if job is None:
        raise not_found("Job not found.")

    # Only the creator or an Admin/Super Admin can view a job
    if not current_user.is_admin and job.created_by != current_user.id:
        raise not_found("Job not found.")

    return job


async def claim_next_job(db: AsyncSession, worker_id: str) -> AIJob | None:
    return await claim_next_queued_job(db, worker_id)


async def mark_job_succeeded(
    db: AsyncSession,
    job_id: uuid.UUID,
    result: dict,
) -> AIJob:
    job = await get_job_by_id(db, job_id)
    if job is None:
        raise ValueError(f"Job not found: {job_id}")

    job.status = "succeeded"
    job.result = result
    job.error = None
    job.locked_by = None
    job.locked_at = None
    job.finished_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(job)
    return job


async def mark_job_failed_or_retry(
    db: AsyncSession,
    job_id: uuid.UUID,
    error_message: str,
    base_delay_seconds: int | None = None,
) -> AIJob:
    job = await get_job_by_id(db, job_id)
    if job is None:
        raise ValueError(f"Job not found: {job_id}")

    delay_base = (
        base_delay_seconds
        if base_delay_seconds is not None
        else settings.JOB_RETRY_BASE_DELAY_SECONDS
    )
    cleaned_error = _clean_error(error_message)
    now = datetime.now(timezone.utc)

    job.error = cleaned_error
    job.locked_by = None
    job.locked_at = None

    if job.attempts < job.max_attempts:
        # Growing exponential delay: base * 2^(attempts - 1)
        backoff_seconds = delay_base * (2 ** max(0, job.attempts - 1))
        job.status = "queued"
        job.run_after = now + timedelta(seconds=backoff_seconds)
        logger.warning(
            "Job %s failed on attempt %s/%s; re-queued to run in %ss.",
            job.id,
            job.attempts,
            job.max_attempts,
            backoff_seconds,
        )
    else:
        job.status = "failed"
        job.finished_at = now
        logger.error(
            "Job %s permanently failed after %s attempts: %s",
            job.id,
            job.attempts,
            cleaned_error,
        )

    await db.commit()
    await db.refresh(job)
    return job


async def requeue_stuck_jobs(
    db: AsyncSession,
    timeout_minutes: int | None = None,
) -> int:
    """Recover jobs stuck in 'running' longer than the timeout window."""
    timeout = (
        timeout_minutes
        if timeout_minutes is not None
        else settings.JOB_STUCK_TIMEOUT_MINUTES
    )
    stuck_jobs = await find_stuck_jobs(db, timeout_minutes=timeout)
    if not stuck_jobs:
        return 0

    now = datetime.now(timezone.utc)
    for job in stuck_jobs:
        job.locked_by = None
        job.locked_at = None
        job.error = "Worker timeout: job was stuck in running state."

        if job.attempts < job.max_attempts:
            job.status = "queued"
            job.run_after = now
        else:
            job.status = "failed"
            job.finished_at = now

    await db.commit()
    return len(stuck_jobs)
