"""Attempts and marking: database queries aligned to ``01_schema.sql`` v2."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.quizzes import Attempt, AttemptAnswer, Quiz


async def get_attempt(session: AsyncSession, attempt_id: UUID, lock: bool = False) -> Attempt | None:
    stmt = select(Attempt).where(Attempt.id == attempt_id)
    return await session.scalar(stmt.with_for_update() if lock else stmt)


async def expired(session: AsyncSession, before: datetime, *where) -> list[Attempt]:
    stmt = (
        select(Attempt)
        .join(Quiz, Quiz.id == Attempt.quiz_id)
        .where(Attempt.status == "in_progress", Attempt.expires_at < before, *where)
        .limit(100)
        .with_for_update(of=Attempt, skip_locked=True)
    )
    return list(await session.scalars(stmt))


async def answers(session: AsyncSession, attempt_id: UUID) -> dict[UUID, AttemptAnswer]:
    stmt = select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt_id)
    return {a.question_id: a for a in await session.scalars(stmt)}


def summaries_query(quiz_id: UUID | None = None, user_id: UUID | None = None) -> Select:
    """(Attempt, Quiz) rows, newest first."""
    stmt = select(Attempt, Quiz).join(Quiz, Quiz.id == Attempt.quiz_id)
    if quiz_id:
        stmt = stmt.where(Attempt.quiz_id == quiz_id)
    if user_id:
        stmt = stmt.where(Attempt.user_id == user_id)
    return stmt.order_by(Attempt.started_at.desc(), Attempt.id)
