"""Saves every successful AI call to ``usage_events`` without slowing or breaking the call itself."""

import asyncio
import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.llm.schemas import UsageRecord
from app.ai.llm.usage import set_usage_sink
from app.core.database import SessionFactory
from app.core.usage_context import usage_job_id, usage_user_id
from app.repositories.usage import record_usage_event

logger = logging.getLogger("ai.llm.usage")
_pending: set[asyncio.Task[None]] = set()


async def _save(
    record: UsageRecord,
    user_id: UUID | None,
    job_id: UUID | None,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    try:
        async with session_factory() as session:
            await record_usage_event(
                session,
                record,
                user_id=user_id,
                course_id=UUID(record.course_id) if record.course_id else None,
                job_id=job_id,
            )
            await session.commit()
    except Exception:
        # Accounting must never break the learner's or trainer's request.
        logger.exception("usage_event_not_saved")


def install_usage_sink(session_factory: async_sessionmaker[AsyncSession] = SessionFactory) -> None:
    def sink(record: UsageRecord) -> None:
        logger.info(record.model_dump_json())
        if not record.success:  # the table has no error column; failures stay in the log
            return
        task = asyncio.get_running_loop().create_task(
            _save(record, usage_user_id.get(), usage_job_id.get(), session_factory)
        )
        _pending.add(task)
        task.add_done_callback(_pending.discard)

    set_usage_sink(sink)


async def flush_usage() -> None:
    if _pending:
        await asyncio.gather(*list(_pending))


async def close_usage_sink() -> None:
    set_usage_sink(None)
    await flush_usage()
