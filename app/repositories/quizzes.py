"""Quizzes and questions: database queries aligned to ``01_schema.sql`` v2."""

from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import Document, DocumentChunk
from app.models.quizzes import Attempt, Question, QuestionSource, Quiz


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


async def sources(session: AsyncSession, quiz_id: UUID) -> dict[UUID, list[dict]]:
    """The passages each question was written from."""
    stmt = (
        select(
            QuestionSource.question_id, DocumentChunk.id, Document.filename, DocumentChunk.page_number,
            DocumentChunk.content,
        )
        .join(Question, Question.id == QuestionSource.question_id)
        .join(DocumentChunk, DocumentChunk.id == QuestionSource.chunk_id)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(Question.quiz_id == quiz_id)
        .order_by(Document.filename, DocumentChunk.chunk_index)
    )
    out: dict[UUID, list[dict]] = {}
    for question_id, chunk_id, document, page, content in (await session.execute(stmt)).all():
        out.setdefault(question_id, []).append(
            {"chunk_id": chunk_id, "document": document, "page": page, "content": content}
        )
    return out
