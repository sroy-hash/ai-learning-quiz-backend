"""Single-org v2 PostgreSQL + pgvector chunk search repository (``01_schema.sql``)."""
from __future__ import annotations

import asyncio
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import text

from app.ai.retrieval.schemas import ChunkCandidate

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

# People ask in whole sentences. Demanding every word ("&") finds a passage only when it happens to use all of
# them, so any meaningful word may match ("|") and the rank puts the passages with the most of them first.
ANY_WORD_TSQUERY = "replace(plainto_tsquery('english', :query)::text, '&', '|')::tsquery"


async def run_one_at_a_time(session: Any, stmt: Any, params: dict | None = None) -> Any:
    """One connection cannot run two searches at once, and the hybrid search starts both together."""
    info = getattr(session, "info", None)
    lock = info.setdefault("chunk_search_lock", asyncio.Lock()) if isinstance(info, dict) else asyncio.Lock()
    async with lock:
        return await (session.execute(stmt, params) if params is not None else session.execute(stmt))


class ChunkRepository:
    """Course-scoped PostgreSQL + pgvector chunk search repository aligned with ``01_schema.sql``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def keyword_search(
        self,
        *,
        course_id: UUID,
        query: str,
        limit: int = 20,
    ) -> list[ChunkCandidate]:
        sql = text(
            f"""
            SELECT
                dc.id AS chunk_id,
                dc.document_id,
                d.filename AS document_name,
                dc.page_number,
                dc.content,
                ts_rank(dc.tsv, {ANY_WORD_TSQUERY}) AS score
            FROM document_chunks dc
            JOIN documents d
              ON d.id = dc.document_id
             AND d.course_id = dc.course_id
            WHERE dc.course_id = :course_id
              AND d.status = 'ready'
              AND dc.tsv @@ {ANY_WORD_TSQUERY}
            ORDER BY score DESC, dc.id
            LIMIT :limit
            """
        )
        result = await run_one_at_a_time(
            self._session,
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
        result = await run_one_at_a_time(
            self._session,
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
