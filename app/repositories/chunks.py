"""Chunk queries for the AI team (insert, delete by document, keyword and vector search inputs); every
function takes org_id and course_id. Owner: B2 with AI1 and AI2.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import Select, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import TSV_CONFIG, DocumentChunk


def _scope(org_id: UUID, course_id: UUID) -> tuple[Any, Any]:
    return DocumentChunk.org_id == org_id, DocumentChunk.course_id == course_id


async def insert_chunks(
    session: AsyncSession, org_id: UUID, course_id: UUID, document_id: UUID, rows: list[dict[str, Any]]
) -> None:
    """rows: chunk_index, page_number, content, token_count, embedding. The caller commits."""
    session.add_all(
        [DocumentChunk(**r, org_id=org_id, course_id=course_id, document_id=document_id) for r in rows]
    )


async def delete_by_document(session: AsyncSession, org_id: UUID, course_id: UUID, document_id: UUID) -> None:
    await session.execute(
        delete(DocumentChunk).where(*_scope(org_id, course_id), DocumentChunk.document_id == document_id)
    )


def by_document_query(org_id: UUID, course_id: UUID, document_id: UUID) -> Select:
    stmt = select(DocumentChunk).where(*_scope(org_id, course_id), DocumentChunk.document_id == document_id)
    return stmt.order_by(DocumentChunk.chunk_index)


async def keyword_search(session: AsyncSession, org_id: UUID, course_id: UUID, query: str, top_k: int) -> list[Any]:
    """(chunk, score) pairs, best first."""
    tsq = func.websearch_to_tsquery(TSV_CONFIG, query)
    score = func.ts_rank_cd(DocumentChunk.tsv, tsq).label("score")
    stmt = select(DocumentChunk, score).where(*_scope(org_id, course_id), DocumentChunk.tsv.op("@@")(tsq))
    return list((await session.execute(stmt.order_by(score.desc()).limit(top_k))).all())


async def vector_search(
    session: AsyncSession, org_id: UUID, course_id: UUID, embedding: list[float], top_k: int
) -> list[Any]:
    """(chunk, score) pairs, best first; score is cosine similarity."""
    distance = DocumentChunk.embedding.cosine_distance(embedding)
    stmt = select(DocumentChunk, (1 - distance).label("score")).where(*_scope(org_id, course_id))
    return list((await session.execute(stmt.order_by(distance).limit(top_k))).all())
