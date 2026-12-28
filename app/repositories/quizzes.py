"""Quizzes and questions: database queries aligned to ``01_schema.sql`` v2."""

from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.quizzes import Attempt, Question, Quiz


def quizzes_query(course_id: UUID, status: str | None) -> Select:
    stmt = select(Quiz).where(Quiz.course_id == course_id)
    if status:
        stmt = stmt.where(Quiz.status == status)
    return stmt.order_by(Quiz.created_at.desc(), Quiz.id)


async def get_quiz(session: AsyncSession, quiz_id: UUID, lock: str | None = None) -> Quiz | None:
    """lock='update' for edits; lock='share' while starting an attempt."""
    stmt = select(Quiz).where(Quiz.id == quiz_id)
    if lock:
        stmt = stmt.with_for_update(read=lock == "share")
    return await session.scalar(stmt)


async def list_questions(session: AsyncSession, quiz_id: UUID) -> list[Question]:
    stmt = select(Question).where(Question.quiz_id == quiz_id)
    return list(await session.scalars(stmt.order_by(Question.position, Question.id)))


async def get_question(session: AsyncSession, quiz_id: UUID, question_id: UUID) -> Question | None:
    stmt = select(Question).where(Question.quiz_id == quiz_id, Question.id == question_id)
    return await session.scalar(stmt)


async def next_position(session: AsyncSession, quiz_id: UUID) -> int:
    stmt = select(func.coalesce(func.max(Question.position), 0)).where(Question.quiz_id == quiz_id)
    return (await session.scalar(stmt) or 0) + 1


async def has_attempts(session: AsyncSession, quiz_id: UUID) -> bool:
    stmt = select(Attempt.id).where(Attempt.quiz_id == quiz_id).limit(1)
    return await session.scalar(stmt) is not None
