from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING
from uuid import UUID

from app.ai.retrieval.schemas import ChunkCandidate
from app.repositories import chunks as chunk_repo

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class ChunkRepository:
    """Course-scoped PostgreSQL + pgvector chunk search repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def keyword_search(
        self,
        *,
        org_id: UUID,
        course_id: UUID,
        query: str,
        limit: int = 20,
    ) -> list[ChunkCandidate]:
        del org_id
        rows = await chunk_repo.keyword_search(self._session, course_id, query, limit)
        return [
            ChunkCandidate(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                document_name=filename,
                page_number=chunk.page_number,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                score=float(score),
            )
            for chunk, filename, score in rows
        ]

    async def semantic_search(
        self,
        *,
        org_id: UUID,
        course_id: UUID,
        query_embedding: Sequence[float],
        limit: int = 20,
    ) -> list[ChunkCandidate]:
        del org_id
        rows = await chunk_repo.vector_search(self._session, course_id, list(query_embedding), limit)
        return [
            ChunkCandidate(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                document_name=filename,
                page_number=chunk.page_number,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                score=float(score),
            )
            for chunk, filename, score in rows
        ]
