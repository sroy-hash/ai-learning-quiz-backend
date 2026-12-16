import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document


async def update_document_status(
    db: AsyncSession,
    document_id: uuid.UUID,
    status: str,
    error_message: str | None = None,
):
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )

    document = result.scalar_one_or_none()

    if document is None:
        raise ValueError("Document not found.")

    document.status = status
    document.error_message = error_message

    await db.commit()
    await db.refresh(document)

    return document