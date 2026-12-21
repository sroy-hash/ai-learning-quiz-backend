"""Single-org v2 PostgreSQL + pgvector chunk search repository (``01_schema.sql``)."""
from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import text

from app.ai.retrieval.schemas import ChunkCandidate

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class ChunkRepository:
    """Course-scoped PostgreSQL + pgvector chunk search repository aligned with ``01_schema.sql``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def keyword_search(
        self,
        *,
        org_id: UUID | None = None,  # Accepted for backwards compatibility; ignored in single-org v2 schema
        course_id: UUID,
        query: str,
        limit: int = 20,
    ) -> list[ChunkCandidate]:
        sql = text(
            """
            SELECT
                dc.id AS chunk_id,
                dc.document_id,
                d.filename AS document_name,
                dc.page_number,
                dc.content,
                ts_rank_cd(dc.tsv, plainto_tsquery('english', :query)) AS score
            FROM document_chunks dc
            JOIN documents d
              ON d.id = dc.document_id
             AND d.course_id = dc.course_id
            WHERE dc.course_id = :course_id
              AND d.status = 'ready'
              AND dc.tsv @@ plainto_tsquery('english', :query)
            ORDER BY score DESC
            LIMIT :limit
            """
        )
        result = await self._session.execute(
            sql,
            {
                "course_id": course_id,
                "query": query,
                "limit": limit,
            },
        )
        return [
            ChunkCandidate(
                chunk_id=row.chunk_id,
                document_id=row.document_id,
                document_name=row.document_name,
                page_number=row.page_number,
                content=row.content,
                score=float(row.score),
            )
            for row in result.mappings()
        ]

    async def semantic_search(
        self,
        *,
        org_id: UUID | None = None,  # Accepted for backwards compatibility; ignored in single-org v2 schema
        course_id: UUID,
        query_embedding: Sequence[float],
        limit: int = 20,
    ) -> list[ChunkCandidate]:
        vector_literal = "[" + ",".join(f"{x:.8f}" for x in query_embedding) + "]"
        sql = text(
            """
            SELECT
                dc.id AS chunk_id,
                dc.document_id,
                d.filename AS document_name,
                dc.page_number,
                dc.content,
                1 - (dc.embedding <=> CAST(:embedding AS vector)) AS score
            FROM document_chunks dc
            JOIN documents d
              ON d.id = dc.document_id
             AND d.course_id = dc.course_id
            WHERE dc.course_id = :course_id
              AND d.status = 'ready'
            ORDER BY dc.embedding <=> CAST(:embedding AS vector) ASC
            LIMIT :limit
            """
        )
        result = await self._session.execute(
            sql,
            {
                "course_id": course_id,
                "embedding": vector_literal,
                "limit": limit,
            },
        )
        return [
            ChunkCandidate(
                chunk_id=row.chunk_id,
                document_id=row.document_id,
                document_name=row.document_name,
                page_number=row.page_number,
                content=row.content,
                score=float(row.score),
            )
            for row in result.mappings()
        ]
