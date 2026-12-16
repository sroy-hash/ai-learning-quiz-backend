"""Quizzes and questions: database queries. Owner: B2.

Every query on a tenant table takes org_id as a required argument.
"""

from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.quizzes import Attempt, Question, Quiz


def quizzes_query(org_id: UUID, course_id: UUID, status: str | None) -> Select:
    stmt = select(Quiz).where(Quiz.org_id == org_id, Quiz.course_id == course_id)
    if status:
        stmt = stmt.where(Quiz.status == status)
    return stmt.order_by(Quiz.created_at.desc(), Quiz.id)


async def get_quiz(session: AsyncSession, org_id: UUID, quiz_id: UUID, lock: str | None = None) -> Quiz | None:
    """lock='update' for edits; lock='share' while starting an attempt, so publish state cannot change under it."""
    stmt = select(Quiz).where(Quiz.org_id == org_id, Quiz.id == quiz_id)
    if lock:
        stmt = stmt.with_for_update(read=lock == "share")
    return await session.scalar(stmt)


async def list_questions(session: AsyncSession, org_id: UUID, quiz_id: UUID) -> list[Question]:
    stmt = select(Question).where(Question.org_id == org_id, Question.quiz_id == quiz_id)
    return list(await session.scalars(stmt.order_by(Question.position, Question.id)))


async def get_question(session: AsyncSession, org_id: UUID, quiz_id: UUID, question_id: UUID) -> Question | None:
    stmt = select(Question).where(Question.org_id == org_id, Question.quiz_id == quiz_id, Question.id == question_id)
    return await session.scalar(stmt)


async def next_position(session: AsyncSession, org_id: UUID, quiz_id: UUID) -> int:
    stmt = select(func.coalesce(func.max(Question.position), 0)).where(
        Question.org_id == org_id, Question.quiz_id == quiz_id
    )
    return (await session.scalar(stmt) or 0) + 1


async def has_attempts(session: AsyncSession, org_id: UUID, quiz_id: UUID) -> bool:
    stmt = select(Attempt.id).where(Attempt.org_id == org_id, Attempt.quiz_id == quiz_id).limit(1)
    return await session.scalar(stmt) is not None
