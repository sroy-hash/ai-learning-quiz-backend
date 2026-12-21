
"""
Background worker for processing AI jobs.

Responsibilities:
- Claim queued jobs safely.
- Dispatch jobs to AI integration handlers.
- Update job status and results.
- Retry failed jobs up to 3 times.
- Recover jobs stuck in the running state.

The worker does not implement AI algorithms.
"""

import asyncio
import logging
import signal

from app.services.jobs import (
    claim_next_job,
    complete_job,
    fail_job,
    recover_stuck_jobs,
)
from app.services.job_handlers import dispatch_job

logger = logging.getLogger(__name__)

POLL_INTERVAL = 3
MAX_RETRIES = 3
RECOVERY_INTERVAL = 60


async def process_job(job):
    """Process one claimed job."""

    job_id = job.id

    logger.info(
        "Processing job %s of type %s",
        job_id,
        job.type,
    )

    try:
        # Delegate actual AI work to the integration handler.
        result = await dispatch_job(
            job_type=job.type,
            payload=job.payload,
            org_id=job.org_id,
        )

        # Mark job as successfully completed.
        await complete_job(
            job_id=job_id,
            result=result,
        )

        logger.info("Job %s completed successfully", job_id)

    except Exception as exc:
        logger.exception("Job %s failed", job_id)

        # Retry or permanently fail based on attempt count.
        await fail_job(
            job_id=job_id,
            error=str(exc),
            max_retries=MAX_RETRIES,
        )


async def run_worker():
    """Main background worker loop."""

    logger.info("AI background worker started")

    last_recovery = 0

    while True:
        try:
            # Periodically recover jobs stuck for over 10 minutes.
            loop = asyncio.get_running_loop()
            now = loop.time()

            if now - last_recovery >= RECOVERY_INTERVAL:
                await recover_stuck_jobs(
                    timeout_minutes=10,
                )
                last_recovery = now

            # Claim the oldest available queued job.
            job = await claim_next_job()

            if job is None:
                await asyncio.sleep(POLL_INTERVAL)
                continue

            await process_job(job)

        except asyncio.CancelledError:
            logger.info("Worker shutdown requested")
            raise

        except Exception:
            logger.exception("Unexpected worker error")
            await asyncio.sleep(POLL_INTERVAL)


async def main():
    """Worker entry point."""

    await run_worker()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Worker stopped")
