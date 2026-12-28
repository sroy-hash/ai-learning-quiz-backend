"""Documents: database queries aligned to ``01_schema.sql`` v2."""

from typing import Any
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import Document, DocumentChunk
from app.models.platform import AiJob
from app.repositories import jobs as jobs_repo


def documents_query(course_id: UUID, status: str | None) -> Select:
    stmt = select(Document).where(Document.course_id == course_id)
    if status:
        stmt = stmt.where(Document.status == status)
    return stmt.order_by(Document.created_at.desc(), Document.id)


async def get_document(session: AsyncSession, document_id: UUID, lock: bool = False) -> Document | None:
    stmt = select(Document).where(Document.id == document_id)
    return await session.scalar(stmt.with_for_update() if lock else stmt)


async def get_by_content_hash(session: AsyncSession, course_id: UUID, content_hash: str) -> Document | None:
    stmt = select(Document).where(Document.course_id == course_id, Document.content_hash == content_hash)
    return await session.scalar(stmt)


async def chunk_counts(session: AsyncSession, ids: list[UUID]) -> dict[UUID, int]:
    if not ids:
        return {}
    stmt = select(DocumentChunk.document_id, func.count()).where(DocumentChunk.document_id.in_(ids))
    return dict((await session.execute(stmt.group_by(DocumentChunk.document_id))).all())


async def storage_paths(session: AsyncSession, course_id: UUID) -> list[str]:
    stmt = select(Document.storage_path).where(Document.course_id == course_id)
    return list(await session.scalars(stmt))


async def enqueue(
    session: AsyncSession,
    user_id: UUID,
    job_type: str,
    payload: dict[str, Any],
    *,
    course_id: UUID | None = None,
) -> AiJob:
    """Insert a queued ai_jobs row in the caller's transaction."""
    return await jobs_repo.enqueue_job(
        session,
        job_type=job_type,
        payload=payload,
        course_id=course_id,
        created_by=user_id,
    )
