"""Topic-scoped retrieval adapter contract for quiz and assignment generation.

Unlike the tutor's natural-language ``HybridRetriever.retrieve()`` consumer,
quiz and assignment generation need chunks scoped by ``(course_id, topic_ids)``
using genuine document-to-topic metadata and ``status = 'ready'`` filtering.
Do NOT pass topic UUIDs as natural-language search queries.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.ai.quiz.dependencies import SourceChunk


class TopicChunkRecord(BaseModel):
    """Repository row shape carrying topic metadata for ready-document chunks."""

    model_config = ConfigDict(frozen=True)

    chunk_id: UUID
    document_id: UUID
    course_id: UUID
    topic_id: UUID
    document_name: str
    page_number: int | None = None
    content: str
    document_status: str = "ready"


class TopicChunkRepositoryProtocol(Protocol):
    """Backend repository contract for topic-scoped chunk lookup.

    Implementations MUST enforce ``course_id``, ``topic_ids``, and
    ready-document filtering.
    """

    async def get_chunks_for_topics(
        self,
        *,
        course_id: UUID,
        topic_ids: Sequence[UUID],
    ) -> Sequence[TopicChunkRecord]: ...


class TopicRetrieverAdapter:
    """Adapts ``TopicChunkRepositoryProtocol`` to quiz generation's ``QuizRetriever``."""

    def __init__(self, repository: TopicChunkRepositoryProtocol) -> None:
        self._repository = repository

    async def get_topic_chunks(
        self,
        course_id: UUID,
        topic_ids: list[UUID],
    ) -> list[SourceChunk]:
        if not topic_ids:
            return []

        topic_set = set(topic_ids)
        records = await self._repository.get_chunks_for_topics(
            course_id=course_id,
            topic_ids=topic_ids,
        )
        # Defense-in-depth filtering at the AI boundary in addition to repo SQL.
        return [
            SourceChunk(
                chunk_id=r.chunk_id,
                topic_id=r.topic_id,
                document_name=r.document_name,
                page_number=r.page_number,
                content=r.content,
            )
            for r in records
            if r.course_id == course_id
            and r.topic_id in topic_set
            and r.document_status == "ready"
        ]
