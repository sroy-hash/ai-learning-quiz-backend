"""Authorized backend SQLAlchemy adapters for the MCP server (``01_schema.sql`` v2)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.retrieval.topic_adapter import TopicChunkRecord
from app.models.content import Document, DocumentChunk, Topic
from app.models.quizzes import Question, Quiz


class SQLPublishedQuizRepository:
    """Implements ``PublishedQuizRepositoryProtocol`` against ``quizzes``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_published_quizzes(
        self,
        *,
        course_id: UUID,
    ) -> list[dict[str, Any]]:
        stmt = (
            select(Quiz, func.count(Question.id).label("q_count"))
            .outerjoin(Question, Question.quiz_id == Quiz.id)
            .where(Quiz.course_id == course_id, Quiz.status == "published")
            .group_by(Quiz.id)
            .order_by(Quiz.published_at.desc())
        )
        rows = (await self._session.execute(stmt)).all()
        return [
            {
                "quiz_id": quiz.id,
                "title": quiz.title,
                "difficulty": quiz.difficulty,
                "status": quiz.status,
                "question_count": int(q_count or 0),
            }
            for quiz, q_count in rows
        ]


class SQLCourseTopicsRepository:
    """Implements ``CourseTopicsRepositoryProtocol`` against ``topics``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_topics(
        self,
        *,
        course_id: UUID,
    ) -> list[dict[str, Any]]:
        stmt = (
            select(Topic)
            .where(Topic.course_id == course_id)
            .order_by(Topic.position.asc())
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [
            {"topic_id": str(t.id), "title": t.title, "position": t.position}
            for t in rows
        ]


class SQLTopicChunkRepository:
    """Implements ``TopicChunkRepositoryProtocol`` against ``documents`` + ``document_chunks``.

    A document without a topic counts under the id of its course, so "all material" can include it.
    ``document_ids`` narrows the result to those files.
    """

    def __init__(self, session: AsyncSession, document_ids: Sequence[UUID] = ()) -> None:
        self._session = session
        self._document_ids = list(document_ids)

    async def get_chunks_for_topics(
        self,
        *,
        course_id: UUID,
        topic_ids: Sequence[UUID],
    ) -> list[TopicChunkRecord]:
        if not topic_ids:
            return []
        topic = func.coalesce(Document.topic_id, Document.course_id)
        stmt = (
            select(DocumentChunk, Document.filename, topic, Document.status)
            .join(
                Document,
                (Document.id == DocumentChunk.document_id)
                & (Document.course_id == DocumentChunk.course_id),
            )
            .where(
                DocumentChunk.course_id == course_id,
                topic.in_(list(topic_ids)),
                Document.status == "ready",
            )
            .order_by(DocumentChunk.document_id.asc(), DocumentChunk.chunk_index.asc())
        )
        if self._document_ids:
            stmt = stmt.where(Document.id.in_(self._document_ids))
        rows = (await self._session.execute(stmt)).all()
        return [
            TopicChunkRecord(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                course_id=chunk.course_id,
                topic_id=topic_id,
                document_name=filename,
                page_number=chunk.page_number,
                content=chunk.content,
                document_status=status,
            )
            for chunk, filename, topic_id, status in rows
        ]
