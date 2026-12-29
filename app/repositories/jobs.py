"""Unified PostgreSQL ``ai_jobs`` repository (single-org v2, ``01_schema.sql``)."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform import AiJob


async def enqueue_job(
    session: AsyncSession,
    *,
    job_type: str,
    payload: dict[str, Any],
    created_by: UUID | None = None,
    course_id: UUID | None = None,
    max_attempts: int = 3,
) -> AiJob:
    job = AiJob(
        type=job_type,
        status="queued",
        course_id=course_id,
        payload=payload,
        created_by=created_by,
        max_attempts=max_attempts,
    )
    session.add(job)
    await session.flush()
    await session.refresh(job)
    return job


async def get_job(session: AsyncSession, job_id: UUID) -> AiJob | None:
    return (await session.execute(select(AiJob).where(AiJob.id == job_id))).scalar_one_or_none()


async def claim_next_job(session: AsyncSession, *, worker_id: str) -> AiJob | None:
    """Atomically claim the oldest ready queued job using ``FOR UPDATE SKIP LOCKED``."""
    now = datetime.now(UTC)
    stmt = (
        select(AiJob)
        .where(AiJob.status == "queued", AiJob.run_after <= now)
        .order_by(AiJob.created_at.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    job = (await session.execute(stmt)).scalar_one_or_none()
    if job is None:
        return None
    job.status = "running"
    job.attempts += 1
    job.locked_by = worker_id
    job.locked_at = now
    job.started_at = job.started_at or now
    await session.flush()
    await session.refresh(job)
    return job


async def complete_job(session: AsyncSession, job_id: UUID, *, result: dict[str, Any]) -> None:
    now = datetime.now(UTC)
    await session.execute(
        update(AiJob)
        .where(AiJob.id == job_id)
        .values(status="succeeded", result=result, error=None, locked_by=None, locked_at=None, finished_at=now)
    )


async def fail_job(
    session: AsyncSession,
    job_id: UUID,
    *,
    error: str,
    backoff_seconds: int = 30,
    retry: bool = True,
) -> str:
    """Re-queue with exponential backoff until ``max_attempts`` is exhausted."""
    job = await get_job(session, job_id)
    if job is None:
        return "missing"
    safe_error = error[:1000] if error else "Job failed"
    now = datetime.now(UTC)
    job.locked_by = None
    job.locked_at = None
    job.error = safe_error
    if retry and job.attempts < job.max_attempts:
        delay = backoff_seconds * (2 ** max(0, job.attempts - 1))
        job.status = "queued"
        job.run_after = now + timedelta(seconds=delay)
    else:
        job.status = "failed"
        job.finished_at = now
    await session.flush()
    return job.status


async def recover_stuck_jobs(session: AsyncSession, *, timeout_minutes: int = 10) -> int:
    """Re-queue running jobs whose lock has been held longer than ``timeout_minutes``."""
    cutoff = datetime.now(UTC) - timedelta(minutes=timeout_minutes)
    stmt = (
        update(AiJob)
        .where(AiJob.status == "running", AiJob.locked_at < cutoff)
        .values(status="queued", locked_by=None, locked_at=None, run_after=datetime.now(UTC))
    )
    res = await session.execute(stmt)
    return res.rowcount or 0


async def worker_is_silent(session: AsyncSession, *, minutes: int = 2) -> bool:
    """A ready job has waited this long while nothing is running: no worker is picking up work."""
    cutoff = datetime.now(UTC) - timedelta(minutes=minutes)
    waiting = select(AiJob.id).where(AiJob.status == "queued", AiJob.run_after < cutoff).exists()
    alive = select(AiJob.id).where(AiJob.status == "running", AiJob.locked_at >= cutoff).exists()
    return bool(await session.scalar(select(waiting & ~alive)))


async def touch_job(session: AsyncSession, job_id: UUID, *, worker_id: str) -> None:
    """Renew the lock of a job that is still being worked on, so recovery leaves it alone."""
    await session.execute(
        update(AiJob)
        .where(AiJob.id == job_id, AiJob.status == "running", AiJob.locked_by == worker_id)
        .values(locked_at=datetime.now(UTC))
    )
