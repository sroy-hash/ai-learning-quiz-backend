import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import AIJob


async def create_job_record(
    db: AsyncSession,
    job_type: str,
    payload: dict,
    course_id: uuid.UUID | None = None,
    created_by: uuid.UUID | None = None,
    max_attempts: int = 3,
) -> AIJob:
    job = AIJob(
        type=job_type,
        status="queued",
        course_id=course_id,
        payload=payload,
        created_by=created_by,
        max_attempts=max_attempts,
    )
    db.add(job)
    await db.flush()
    await db.refresh(job)
    return job


async def get_job_by_id(db: AsyncSession, job_id: uuid.UUID) -> AIJob | None:
    result = await db.execute(select(AIJob).where(AIJob.id == job_id))
    return result.scalar_one_or_none()


async def claim_next_queued_job(db: AsyncSession, worker_id: str) -> AIJob | None:
    """Atomically claim the oldest queued job due to run using SKIP LOCKED."""
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(AIJob)
        .where(AIJob.status == "queued", AIJob.run_after <= now)
        .order_by(AIJob.run_after.asc(), AIJob.created_at.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    job = result.scalar_one_or_none()
    if job is None:
        return None

    job.status = "running"
    job.locked_by = worker_id
    job.locked_at = now
    if job.started_at is None:
        job.started_at = now
    job.attempts = job.attempts + 1
    await db.commit()
    await db.refresh(job)
    return job


async def find_stuck_jobs(
    db: AsyncSession,
    timeout_minutes: int,
) -> list[AIJob]:
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=timeout_minutes)
    result = await db.execute(
        select(AIJob)
        .where(AIJob.status == "running", AIJob.locked_at < cutoff)
        .with_for_update(skip_locked=True)
    )
    return list(result.scalars().all())
