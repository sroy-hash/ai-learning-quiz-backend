"""Unified PostgreSQL ``ai_jobs`` repository (single-org v2, ``01_schema.sql``)."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import Document
from app.models.platform import AiJob, EvaluationRun

RETRY_DELAYS = (5, 30, 120)  # seconds before the second, third, ... try
STOPPED = "The server stopped while it was working on this. Please try again."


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


async def complete_job(
    session: AsyncSession, job_id: UUID, *, result: dict[str, Any], attempt: int | None = None
) -> bool:
    """``attempt``: only if this try still owns the job. False when another worker has taken it over."""
    now = datetime.now(UTC)
    stmt = update(AiJob).where(AiJob.id == job_id)
    if attempt is not None:
        stmt = stmt.where(AiJob.status == "running", AiJob.attempts == attempt)
    done = await session.execute(
        stmt.values(status="succeeded", result=result, error=None, locked_by=None, locked_at=None, finished_at=now)
    )
    return bool(done.rowcount)


async def _close_subject(session: AsyncSession, job: AiJob, error: str) -> None:
    """After the last try, what the job worked on must not look busy for ever."""
    if job.type == "ingest" and (job.payload or {}).get("document_id"):
        await session.execute(
            update(Document)
            .where(Document.id == UUID(str(job.payload["document_id"])), Document.status.in_(("uploaded", "processing")))
            .values(status="failed", error_message=error)
        )
    elif job.type == "evaluation":
        await session.execute(
            update(EvaluationRun)
            .where(EvaluationRun.job_id == job.id, EvaluationRun.status.in_(("queued", "running")))
            .values(status="failed", finished_at=datetime.now(UTC))
        )


async def fail_job(
    session: AsyncSession,
    job_id: UUID,
    *,
    error: str,
    retry: bool = True,
    attempt: int | None = None,
) -> str:
    """Put the job back in the queue for a later try, or close it after the last one."""
    job = await session.scalar(select(AiJob).where(AiJob.id == job_id).with_for_update())
    if job is None:
        return "missing"
    if attempt is not None and (job.status != "running" or job.attempts != attempt):
        return "taken over"
    safe_error = error[:1000] if error else "Job failed"
    now = datetime.now(UTC)
    job.locked_by = None
    job.locked_at = None
    job.error = safe_error
    if retry and job.attempts < job.max_attempts:
        delay = RETRY_DELAYS[min(max(job.attempts, 1), len(RETRY_DELAYS)) - 1]
        job.status = "queued"
        job.run_after = now + timedelta(seconds=delay)
    else:
        job.status = "failed"
        job.finished_at = now
        await _close_subject(session, job, safe_error)
    await session.flush()
    return job.status


async def recover_stuck_jobs(session: AsyncSession, *, timeout_minutes: int = 10) -> int:
    """Jobs whose worker has been silent this long go back into the queue, or are closed after their last try."""
    now = datetime.now(UTC)
    stuck = await session.scalars(
        select(AiJob)
        .where(AiJob.status == "running", AiJob.locked_at < now - timedelta(minutes=timeout_minutes))
        .with_for_update(skip_locked=True)
    )
    count = 0
    for job in stuck:
        count += 1
        job.locked_by = job.locked_at = None
        if job.attempts < job.max_attempts:
            job.status = "queued"
            job.run_after = now
        else:
            job.status = "failed"
            job.error = STOPPED
            job.finished_at = now
            await _close_subject(session, job, STOPPED)
    await session.flush()
    return count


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
