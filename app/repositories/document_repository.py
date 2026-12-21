import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.reference import DocumentChunk


async def get_document_by_id(
    db: AsyncSession,
    document_id: uuid.UUID,
) -> Document | None:
    result = await db.execute(select(Document).where(Document.id == document_id))
    return result.scalar_one_or_none()


async def list_documents_for_course(
    db: AsyncSession,
    course_id: uuid.UUID,
    status_filter: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Document], int]:
    filters = [Document.course_id == course_id]
    if status_filter is not None:
        filters.append(Document.status == status_filter)

    count_q = select(func.count(Document.id))
    for cond in filters:
        count_q = count_q.where(cond)
    total = (await db.execute(count_q)).scalar_one()

    offset = (page - 1) * page_size
    list_q = select(Document)
    for cond in filters:
        list_q = list_q.where(cond)
    list_q = list_q.order_by(Document.created_at.desc()).offset(offset).limit(page_size)
    items = list((await db.execute(list_q)).scalars().all())
    return items, total


async def list_chunks_for_document(
    db: AsyncSession,
    document_id: uuid.UUID,
    page: int,
    page_size: int,
) -> tuple[list[DocumentChunk], int]:
    total = (
        await db.execute(
            select(func.count(DocumentChunk.id)).where(
                DocumentChunk.document_id == document_id
            )
        )
    ).scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index.asc())
        .offset(offset)
        .limit(page_size)
    )
    return list(result.scalars().all()), total


async def list_chunks_for_course(
    db: AsyncSession,
    course_id: uuid.UUID,
    limit: int = 200,
) -> list[DocumentChunk]:
    result = await db.execute(
        select(DocumentChunk)
        .where(DocumentChunk.course_id == course_id)
        .order_by(DocumentChunk.document_id.asc(), DocumentChunk.chunk_index.asc())
        .limit(limit)
    )
    return list(result.scalars().all())
