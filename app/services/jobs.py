"""Job queue and worker: business rules and lifecycle management. Owner: B3."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from app.core.database import SessionFactory
from app.models.platform import MAX_JOB_ATTEMPTS, AiJob
from app.repositories import jobs as repo


async def claim_next_job() -> AiJob | None:
    async with SessionFactory() as session:
        job = await repo.claim_next(session)
        await session.commit()
        return job


async def complete_job(*, job_id: UUID, result: dict[str, Any] | None = None) -> None:
    async with SessionFactory() as session:
        await repo.mark_succeeded(session, job_id, result)
        await session.commit()


async def fail_job(*, job_id: UUID, error: str, max_retries: int = MAX_JOB_ATTEMPTS) -> None:
    async with SessionFactory() as session:
        await repo.mark_failed(session, job_id, error, max_retries)
        await session.commit()


async def recover_stuck_jobs(*, timeout_minutes: int = 10) -> int:
    async with SessionFactory() as session:
        count = await repo.recover_stuck(session, timeout_minutes)
        await session.commit()
        return count
