"""Documents: database queries. Owner: B2.

Every query on a tenant table takes org_id as a required argument.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import Document, DocumentChunk
from app.models.platform import AiJob


def documents_query(org_id: UUID, course_id: UUID, status: str | None) -> Select:
    stmt = select(Document).where(Document.org_id == org_id, Document.course_id == course_id)
    if status:
        stmt = stmt.where(Document.status == status)
    return stmt.order_by(Document.created_at.desc(), Document.id)


async def get_document(session: AsyncSession, org_id: UUID, document_id: UUID, lock: bool = False) -> Document | None:
    stmt = select(Document).where(Document.org_id == org_id, Document.id == document_id)
    return await session.scalar(stmt.with_for_update() if lock else stmt)


async def chunk_counts(session: AsyncSession, org_id: UUID, ids: list[UUID]) -> dict[UUID, int]:
    stmt = select(DocumentChunk.document_id, func.count()).where(
        DocumentChunk.org_id == org_id, DocumentChunk.document_id.in_(ids)
    )
    return dict((await session.execute(stmt.group_by(DocumentChunk.document_id))).all())


async def storage_paths(session: AsyncSession, org_id: UUID, course_id: UUID) -> list[str]:
    stmt = select(Document.storage_path).where(Document.org_id == org_id, Document.course_id == course_id)
    return list(await session.scalars(stmt))


async def enqueue(session: AsyncSession, org_id: UUID, user_id: UUID, job_type: str, payload: dict[str, Any]) -> AiJob:
    """Insert a queued ai_jobs row in the caller's transaction. B3 owns everything after this."""
    job = AiJob(org_id=org_id, created_by=user_id, type=job_type, payload=payload)
    session.add(job)
    await session.flush()
    await session.refresh(job)
    return job
