"""Single unified background worker for ``ai_jobs`` (single-org v2, ``01_schema.sql``)."""

import asyncio
import logging
import os
import socket
from uuid import UUID

from app.ai.assignments.pipeline import AssignmentRejected
from app.core.database import SessionFactory
from app.core.usage_context import usage_job_id, usage_user_id
from app.repositories import jobs as job_repo
from app.services.job_handlers import JobHandler, dispatch_job
from app.services.usage import flush_usage, install_usage_sink

logger = logging.getLogger(__name__)

POLL_INTERVAL = 3
RECOVERY_INTERVAL = 60


async def process_job(
    job_id: UUID,
    job_type: str,
    payload: dict,
    created_by: UUID | None,
    *,
    session_factory=SessionFactory,
    handlers: dict[str, JobHandler] | None = None,
) -> None:
    """Execute one claimed job WITHOUT holding an open DB transaction during LLM calls."""
    usage_job_id.set(job_id)
    usage_user_id.set(created_by)
    try:
        result = await dispatch_job(
            job_type=job_type,
            payload=payload,
            created_by=created_by,
            job_id=job_id,
            session_factory=session_factory,
            handlers=handlers,
        )
        async with session_factory() as session:
            await job_repo.complete_job(session, job_id, result=result)
            await session.commit()
        logger.info("job_succeeded id=%s type=%s", job_id, job_type)
    except AssignmentRejected as exc:
        # The same model with the same input fails the same way: tell the trainer now instead of after three runs.
        logger.warning("job_rejected id=%s type=%s", job_id, job_type)
        async with session_factory() as session:
            await job_repo.fail_job(session, job_id, error=str(exc), retry=False)
            await session.commit()
    except Exception as exc:
        logger.warning("job_failed id=%s type=%s error_type=%s", job_id, job_type, type(exc).__name__)
        async with session_factory() as session:
            await job_repo.fail_job(session, job_id, error=f"Job failed ({type(exc).__name__}).")
            await session.commit()


async def _keep_lock(job_id: UUID, worker_id: str, *, session_factory=SessionFactory, interval: float = 60) -> None:
    """Local models can need longer than the recovery timeout; without this another worker would run the job again."""
    while True:
        await asyncio.sleep(interval)
        try:
            async with session_factory() as session:
                await job_repo.touch_job(session, job_id, worker_id=worker_id)
                await session.commit()
        except Exception:
            logger.exception("job_lock_not_renewed id=%s", job_id)


async def run_worker(worker_id: str | None = None) -> None:
    wid = worker_id or f"{socket.gethostname()}-{os.getpid()}"
    logger.info("worker_started worker_id=%s", wid)
    install_usage_sink()
    last_recovery = 0.0

    while True:
        try:
            now = asyncio.get_running_loop().time()
            if now - last_recovery >= RECOVERY_INTERVAL:
                async with SessionFactory() as session:
                    recovered = await job_repo.recover_stuck_jobs(session, timeout_minutes=10)
                    await session.commit()
                if recovered:
                    logger.info("recovered_stuck_jobs count=%d", recovered)
                last_recovery = now

            async with SessionFactory() as session:
                job = await job_repo.claim_next_job(session, worker_id=wid)
                if job is None:
                    await session.rollback()
                    job_tuple = None
                else:
                    job_tuple = (job.id, job.type, dict(job.payload), job.created_by)
                    await session.commit()

            if job_tuple is None:
                await asyncio.sleep(POLL_INTERVAL)
                continue

            heartbeat = asyncio.create_task(_keep_lock(job_tuple[0], wid))
            try:
                await process_job(*job_tuple)
            finally:
                heartbeat.cancel()
            await flush_usage()
        except asyncio.CancelledError:
            logger.info("worker_shutdown worker_id=%s", wid)
            raise
        except Exception:
            logger.exception("worker_loop_error")
            await asyncio.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(run_worker())
