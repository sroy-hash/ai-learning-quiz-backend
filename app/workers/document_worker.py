import asyncio
import logging

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.document import Document

from app.services.storage_service import supabase, BUCKET_NAME

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def get_next_document():
    async with SessionLocal() as db:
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

        await db.commit()

        return {
            "id": document.id,
            "storage_path": document.storage_path,
            "mime_type": document.mime_type,
            "filename": document.filename,
        }


def download_document(storage_path: str) -> bytes:
    response = supabase.storage.from_(BUCKET_NAME).download(
        storage_path
    )

    if not response:
        raise ValueError("Unable to download document from storage.")

    return response


async def run_worker():
    logger.info("Document worker started.")

    while True:
        try:
            document = await get_next_document()

            if document is None:
                await asyncio.sleep(5)
                continue

            logger.info(
                "Claimed document: %s",
                document["filename"],
            )

        except Exception:
            logger.exception("Worker encountered an error.")
            await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(run_worker())