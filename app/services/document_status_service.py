import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document


VALID_DOCUMENT_STATUSES = [
    "uploaded",
    "processing",
    "ready",
    "failed",
]

MAX_ERROR_MESSAGE_LENGTH = 1000


def clean_error_message(error_message: str | None) -> str:
    """Make sure a failed document always has a non-empty, bounded error message."""
    if error_message is None:
        return "Document processing failed."

    trimmed = str(error_message).strip()

    if not trimmed:
        return "Document processing failed."

    if len(trimmed) > MAX_ERROR_MESSAGE_LENGTH:
        return trimmed[:MAX_ERROR_MESSAGE_LENGTH]

    return trimmed


async def update_document_status(
    db: AsyncSession,
    document_id: uuid.UUID,
    status: str,
    error_message: str | None = None,
    page_count: int | None = None,
    chunk_count: int | None = None,
) -> Document:
    """Update processing status and optional metadata fields for a document."""
    if status not in VALID_DOCUMENT_STATUSES:
        raise ValueError(
            f"Invalid document status: {status}. "
            f"Allowed values: {VALID_DOCUMENT_STATUSES}"
        )

    if page_count is not None and page_count < 0:
        raise ValueError("page_count cannot be negative.")

    if chunk_count is not None and chunk_count < 0:
        raise ValueError("chunk_count cannot be negative.")

    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    document = result.scalar_one_or_none()

    if document is None:
        raise ValueError("Document not found.")

    document.status = status

    # Matches DB constraint: status <> 'failed' OR error_message IS NOT NULL
    if status == "failed":
        document.error_message = clean_error_message(error_message)
    else:
        document.error_message = None

    if page_count is not None:
        document.page_count = page_count

    if chunk_count is not None:
        document.chunk_count = chunk_count

    try:
        await db.commit()
        await db.refresh(document)
    except Exception:
        await db.rollback()
        raise

    return document
