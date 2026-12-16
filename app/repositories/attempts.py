"""Attempts and marking: database queries. Owner: B2.

Every query on a tenant table takes org_id as a required argument.
"""

from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.quizzes import Attempt, AttemptAnswer, Quiz


async def get_attempt(session: AsyncSession, org_id: UUID, attempt_id: UUID, lock: bool = False) -> Attempt | None:
    stmt = select(Attempt).where(Attempt.org_id == org_id, Attempt.id == attempt_id)
    return await session.scalar(stmt.with_for_update() if lock else stmt)


async def answers(session: AsyncSession, org_id: UUID, attempt_id: UUID) -> dict[UUID, AttemptAnswer]:
    stmt = select(AttemptAnswer).where(AttemptAnswer.org_id == org_id, AttemptAnswer.attempt_id == attempt_id)
    return {a.question_id: a for a in await session.scalars(stmt)}


def summaries_query(org_id: UUID, quiz_id: UUID | None = None, user_id: UUID | None = None) -> Select:
    """(Attempt, Quiz) rows, newest first."""
    stmt = select(Attempt, Quiz).join(Quiz, Quiz.id == Attempt.quiz_id)
    stmt = stmt.where(Attempt.org_id == org_id, Quiz.org_id == org_id)
    if quiz_id:
        stmt = stmt.where(Attempt.quiz_id == quiz_id)
    if user_id:
        stmt = stmt.where(Attempt.user_id == user_id)
    return stmt.order_by(Attempt.started_at.desc(), Attempt.id)
