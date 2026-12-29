"""Single unified background worker for ``ai_jobs`` (single-org v2, ``01_schema.sql``)."""

import asyncio
import logging
import os
import socket
from uuid import UUID

from app.ai.errors import JobRefused, explain, quota_used_up
from app.ai.llm.config import settings as ai_settings
from app.core.database import SessionFactory
from app.core.usage_context import usage_job_id, usage_user_id
from app.repositories import jobs as job_repo
from app.services.job_handlers import JobHandler, dispatch_job
from app.services.usage import flush_usage, install_usage_sink

logger = logging.getLogger(__name__)

POLL_INTERVAL = 1
RECOVERY_INTERVAL = 30
LOCK_RENEWAL = 30  # seconds
SILENT_MINUTES = 3  # a worker that has not renewed its lock for this long is gone
# A last resort: every AI request has its own time limit. A long quiz on a local model takes many minutes.
JOB_TIMEOUT = 3600 if ai_settings.llm_provider == "ollama" else 900


async def process_job(
    job_id: UUID,
    job_type: str,
    payload: dict,
    created_by: UUID | None,
    *,
    session_factory=SessionFactory,
    handlers: dict[str, JobHandler] | None = None,
    attempt: int | None = None,
) -> None:
    """Execute one claimed job WITHOUT holding an open DB transaction during LLM calls."""
    usage_job_id.set(job_id)
    usage_user_id.set(created_by)
    try:
        async with asyncio.timeout(JOB_TIMEOUT):
            result = await dispatch_job(
                job_type=job_type,
                payload=payload,
                created_by=created_by,
                job_id=job_id,
                session_factory=session_factory,
                handlers=handlers,
            )
        async with session_factory() as session:
            mine = await job_repo.complete_job(session, job_id, result=result, attempt=attempt)
            await session.commit()
        logger.info("job_succeeded id=%s type=%s%s", job_id, job_type, "" if mine else " (taken over)")
    except Exception as exc:
        # The same input fails the same way: say so now instead of after three runs.
        final = isinstance(exc, JobRefused) or quota_used_up(exc)
        logger.warning(
            "%s id=%s type=%s error_type=%s", "job_rejected" if final else "job_failed", job_id, job_type,
            type(exc).__name__,
        )
        async with session_factory() as session:
            error = explain(exc) or f"Job failed ({type(exc).__name__})."
            await job_repo.fail_job(session, job_id, error=error, retry=not final, attempt=attempt)
            await session.commit()


async def _keep_lock(job_id: UUID, worker_id: str, *, session_factory=SessionFactory, interval: float = LOCK_RENEWAL) -> None:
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
                    recovered = await job_repo.recover_stuck_jobs(session, timeout_minutes=SILENT_MINUTES)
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
                    attempt = job.attempts
                    await session.commit()

            if job_tuple is None:
                await asyncio.sleep(POLL_INTERVAL)
                continue

            heartbeat = asyncio.create_task(_keep_lock(job_tuple[0], wid))
            try:
                await process_job(*job_tuple, attempt=attempt)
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
