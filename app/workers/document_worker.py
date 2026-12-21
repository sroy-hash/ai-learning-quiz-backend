import asyncio
import logging

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.document import Document
from app.services.document_processing_service import process_document_with_metadata
from app.services.document_status_service import (
    clean_error_message,
    update_document_status,
)
from app.services.storage_service import download_file_from_storage


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

POLL_INTERVAL_SECONDS = 5


async def get_next_document() -> dict | None:
    """Claim the oldest uploaded document and mark it as processing."""
    async with SessionLocal() as db:
        async with db.begin():
            result = await db.execute(
                select(Document)
                .where(Document.status == "uploaded")
                .order_by(Document.created_at.asc())
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            document = result.scalar_one_or_none()

            if document is None:
                return None

            document.status = "processing"
            document.error_message = None

            return {
                "id": document.id,
                "storage_path": document.storage_path,
                "mime_type": document.mime_type,
                "filename": document.filename,
            }


async def process_document(document: dict) -> dict | None:
    """Download, extract text, chunk, and update document status in PostgreSQL."""
    document_id = document["id"]
    filename = document["filename"]

    try:
        # Run blocking storage download and file parsing in a worker thread
        file_content = await asyncio.to_thread(
            download_file_from_storage,
            document["storage_path"],
        )

        result = await asyncio.to_thread(
            process_document_with_metadata,
            file_content,
            document["mime_type"],
        )

        async with SessionLocal() as db:
            await update_document_status(
                db=db,
                document_id=document_id,
                status="ready",
                error_message=None,
                page_count=result["page_count"],
                chunk_count=result["chunk_count"],
            )

        logger.info(
            "Document processed successfully: %s (pages=%s, chunks=%s)",
            filename,
            result["page_count"],
            result["chunk_count"],
        )

        return result

    except Exception as error:
        error_text = clean_error_message(str(error))

        logger.exception(
            "Document processing failed: %s (%s)",
            filename,
            error_text,
        )

        try:
            async with SessionLocal() as db:
                await update_document_status(
                    db=db,
                    document_id=document_id,
                    status="failed",
                    error_message=error_text,
                )
        except Exception:
            logger.exception(
                "Could not save failed status for document: %s",
                document_id,
            )

        return None


async def run_worker():
    """Keep polling for uploaded documents and process them one by one."""
    logger.info("Document worker started.")

    while True:
        try:
            document = await get_next_document()

            if document is None:
                await asyncio.sleep(POLL_INTERVAL_SECONDS)
                continue

            await process_document(document)

        except Exception:
            logger.exception("Worker encountered an unexpected error.")
            await asyncio.sleep(POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    asyncio.run(run_worker())
