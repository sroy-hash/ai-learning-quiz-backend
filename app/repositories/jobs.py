"""Job queue and worker: database queries. Owner: B3."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform import AiJob


async def claim_next(session: AsyncSession) -> AiJob | None:
    """Atomically claim the oldest queued job whose run_after has passed."""
    now = datetime.now(UTC)
    stmt = (
        select(AiJob)
        .where(AiJob.status == "queued", AiJob.run_after <= now)
        .order_by(AiJob.run_after.asc(), AiJob.created_at.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    job = await session.scalar(stmt)
    if job is None:
        return None
    job.status = "running"
    job.attempts = job.attempts + 1
    job.started_at = now
    job.error = None
    await session.flush()
    await session.refresh(job)
    return job


async def mark_succeeded(session: AsyncSession, job_id: UUID, result: dict[str, Any] | None) -> None:
    now = datetime.now(UTC)
    await session.execute(
        update(AiJob)
        .where(AiJob.id == job_id)
        .values(status="succeeded", result=result, error=None, finished_at=now)
    )


async def mark_failed(session: AsyncSession, job_id: UUID, error: str, max_retries: int) -> None:
    now = datetime.now(UTC)
    job = await session.get(AiJob, job_id)
    if job is None:
        return
    if job.attempts < max_retries:
        backoff_seconds = 30 * (2 ** max(job.attempts - 1, 0))
        job.status = "queued"
        job.error = error
        job.run_after = now + timedelta(seconds=backoff_seconds)
    else:
        job.status = "failed"
        job.error = error
        job.finished_at = now
    await session.flush()


async def recover_stuck(session: AsyncSession, timeout_minutes: int) -> int:
    cutoff = datetime.now(UTC) - timedelta(minutes=timeout_minutes)
    stmt = (
        update(AiJob)
        .where(AiJob.status == "running", AiJob.started_at < cutoff)
        .values(status="queued", started_at=None, error="Recovered from stuck running state")
    )
    res = await session.execute(stmt)
    return int(res.rowcount or 0)
