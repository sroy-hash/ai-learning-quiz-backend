"""Course-scoped chunk queries matching ``01_schema.sql`` v2 (single-org Nisum)."""

import asyncio
from typing import Any
from uuid import UUID

from sqlalchemy import Select, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import EMBEDDING_DIM, TSV_CONFIG, Document, DocumentChunk


async def _execute_serially(session: AsyncSession, stmt: Select) -> list[Any]:
    """An AsyncSession cannot execute concurrent statements; serialize hybrid searches."""
    info = getattr(session, "info", None)
    lock = info.setdefault("chunk_search_lock", asyncio.Lock()) if isinstance(info, dict) else asyncio.Lock()
    async with lock:
        return list((await session.execute(stmt)).all())


async def insert_chunks(
    session: AsyncSession,
    course_id: UUID,
    document_id: UUID,
    rows: list[dict[str, Any]],
) -> None:
    """rows: chunk_index, page_number, content, token_count, embedding, optional heading."""
    session.add_all(
        [DocumentChunk(**r, course_id=course_id, document_id=document_id) for r in rows]
    )


async def delete_by_document(session: AsyncSession, course_id: UUID, document_id: UUID) -> None:
    await session.execute(
        delete(DocumentChunk).where(
            DocumentChunk.course_id == course_id,
            DocumentChunk.document_id == document_id,
        )
    )


def by_document_query(course_id: UUID, document_id: UUID) -> Select:
    stmt = select(DocumentChunk).where(
        DocumentChunk.course_id == course_id,
        DocumentChunk.document_id == document_id,
    )
    return stmt.order_by(DocumentChunk.chunk_index)


async def keyword_search(session: AsyncSession, course_id: UUID, query: str, top_k: int) -> list[Any]:
    tsq = func.plainto_tsquery(TSV_CONFIG, query)
    score = func.ts_rank_cd(DocumentChunk.tsv, tsq).label("score")
    stmt = (
        select(DocumentChunk, Document.filename, score)
        .join(Document, (Document.id == DocumentChunk.document_id) & (Document.course_id == DocumentChunk.course_id))
        .where(
            DocumentChunk.course_id == course_id,
            Document.status == "ready",
            DocumentChunk.tsv.op("@@")(tsq),
        )
        .order_by(score.desc())
        .limit(top_k)
    )
    return await _execute_serially(session, stmt)


async def vector_search(
    session: AsyncSession, course_id: UUID, embedding: list[float], top_k: int
) -> list[Any]:
    if len(embedding) != EMBEDDING_DIM:
        raise ValueError(f"Expected {EMBEDDING_DIM}-dimensional query embedding, got {len(embedding)}.")
    distance = DocumentChunk.embedding.cosine_distance(embedding)
    stmt = (
        select(DocumentChunk, Document.filename, (1 - distance).label("score"))
        .join(Document, (Document.id == DocumentChunk.document_id) & (Document.course_id == DocumentChunk.course_id))
        .where(DocumentChunk.course_id == course_id, Document.status == "ready")
        .order_by(distance)
        .limit(top_k)
    )
    return await _execute_serially(session, stmt)
