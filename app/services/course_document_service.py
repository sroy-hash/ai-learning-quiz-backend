import asyncio
import hashlib
import logging
import uuid
from pathlib import Path

from fastapi import UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser
from app.core.errors import AppError, bad_request, conflict, not_found
from app.core.rbac import ensure_course_access
from app.models.document import Document
from app.repositories.document_repository import (
    get_document_by_id,
    list_chunks_for_course,
    list_chunks_for_document,
    list_documents_for_course,
)
from app.repositories.quiz_repository import course_exists, topic_belongs_to_course
from app.schemas.common import Page
from app.schemas.document import (
    ChunkOut,
    DocumentResponse,
    DocumentUploadOut,
    SearchHit,
    SearchRequest,
)
from app.services.ai_provider import _tokenize_keywords
from app.services.document_processor import (
    DOCX_MIME_TYPE,
    MD_MIME_TYPE,
    PDF_MIME_TYPE,
    TXT_MIME_TYPE,
)
from app.services.document_status_service import VALID_DOCUMENT_STATUSES
from app.services.job_service import enqueue_job
from app.services.storage_service import (
    delete_file_from_storage,
    upload_file_to_storage,
)


logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {
    ".pdf": PDF_MIME_TYPE,
    ".docx": DOCX_MIME_TYPE,
    ".txt": TXT_MIME_TYPE,
    ".md": MD_MIME_TYPE,
}
MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024


async def upload_course_document_with_job(
    db: AsyncSession,
    course_id: uuid.UUID,
    file: UploadFile,
    topic_id: uuid.UUID | None,
    current_user: CurrentUser,
) -> DocumentUploadOut:
    """Validate upload, save to Supabase Storage, insert Document, and queue ingest job."""
    await ensure_course_access(db, course_id, current_user)

    if topic_id is not None and not await topic_belongs_to_course(db, topic_id, course_id):
        raise bad_request("topic_id does not belong to this course.")

    original_filename = file.filename or ""
    safe_filename = Path(original_filename).name.strip()
    if not safe_filename:
        raise bad_request("File name is required.")

    extension = Path(safe_filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise AppError(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "unsupported_file_type",
            "Only PDF, DOCX, TXT, and MD files are allowed.",
        )

    content = await file.read()
    if not content:
        raise bad_request("Uploaded file is empty.")

    if len(content) > MAX_FILE_SIZE_BYTES:
        raise AppError(
            status.HTTP_413_CONTENT_TOO_LARGE,
            "file_too_large",
            "File size must not exceed 25 MB.",
        )

    content_hash = hashlib.sha256(content).hexdigest()
    dup_res = await db.execute(
        select(Document.id).where(
            Document.course_id == course_id,
            Document.content_hash == content_hash,
        )
    )
    if dup_res.scalar_one_or_none() is not None:
        raise conflict("This document has already been uploaded to this course.")

    document_id = uuid.uuid4()
    storage_path = f"{document_id}{extension}"
    mime_type = ALLOWED_EXTENSIONS[extension]
    storage_uploaded = False

    try:
        await asyncio.to_thread(upload_file_to_storage, storage_path, content, mime_type)
        storage_uploaded = True

        document = Document(
            id=document_id,
            course_id=course_id,
            topic_id=topic_id,
            filename=safe_filename,
            mime_type=mime_type,
            size_bytes=len(content),
            storage_path=storage_path,
            content_hash=content_hash,
            status="uploaded",
            error_message=None,
            page_count=None,
            chunk_count=0,
            uploaded_by=current_user.id,
        )
        db.add(document)
        await db.flush()

        # Queue background ingest job in the same DB transaction
        job = await enqueue_job(
            db=db,
            job_type="ingest",
            payload={"document_id": str(document.id)},
            course_id=course_id,
            created_by=current_user.id,
            commit=False,
        )
        await db.commit()
        await db.refresh(document)

        return DocumentUploadOut(
            document=DocumentResponse.model_validate(document),
            job_id=job.id,
        )

    except IntegrityError as error:
        await db.rollback()
        if storage_uploaded:
            try:
                await asyncio.to_thread(delete_file_from_storage, storage_path)
            except Exception:
                logger.exception("Cleanup failed for %s", storage_path)
        error_text = str(error.orig) if error.orig is not None else str(error)
        if "documents_course_id_content_hash_key" in error_text:
            raise conflict("This document has already been uploaded to this course.") from error
        raise bad_request("Document violates a database constraint.") from error

    except AppError:
        await db.rollback()
        if storage_uploaded:
            try:
                await asyncio.to_thread(delete_file_from_storage, storage_path)
            except Exception:
                logger.exception("Cleanup failed for %s", storage_path)
        raise

    except Exception:
        await db.rollback()
        if storage_uploaded:
            try:
                await asyncio.to_thread(delete_file_from_storage, storage_path)
            except Exception:
                logger.exception("Cleanup failed for %s", storage_path)
        raise


async def get_course_documents(
    db: AsyncSession,
    course_id: uuid.UUID,
    status_filter: str | None,
    page: int,
    page_size: int,
    current_user: CurrentUser,
) -> Page[DocumentResponse]:
    await ensure_course_access(db, course_id, current_user)

    if status_filter is not None and status_filter not in VALID_DOCUMENT_STATUSES:
        raise bad_request(
            f"Invalid status filter. Allowed: {', '.join(VALID_DOCUMENT_STATUSES)}."
        )

    rows, total = await list_documents_for_course(
        db, course_id, status_filter, page, page_size
    )
    return Page(
        items=[DocumentResponse.model_validate(d) for d in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


async def get_document_chunks(
    db: AsyncSession,
    document_id: uuid.UUID,
    page: int,
    page_size: int,
    current_user: CurrentUser,
) -> Page[ChunkOut]:
    doc = await get_document_by_id(db, document_id)
    if doc is None:
        raise not_found("Document not found.")
    await ensure_course_access(db, doc.course_id, current_user, message="Document not found.")

    rows, total = await list_chunks_for_document(db, document_id, page, page_size)
    return Page(
        items=[ChunkOut.model_validate(c) for c in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


async def search_course_chunks(
    db: AsyncSession,
    course_id: uuid.UUID,
    data: SearchRequest,
    current_user: CurrentUser,
) -> list[SearchHit]:
    """Debug retrieval endpoint over course document_chunks."""
    await ensure_course_access(db, course_id, current_user)

    chunks = await list_chunks_for_course(db, course_id)
    query_words = _tokenize_keywords(data.query)
    if not query_words or not chunks:
        return []

    # Keyword-overlap fallback until the AI team wires pgvector hybrid search
    mode_used = "keyword_fallback" if data.mode in ("semantic", "hybrid") else "keyword"
    scored = []
    for chunk in chunks:
        chunk_words = _tokenize_keywords(chunk.content)
        overlap = len(query_words.intersection(chunk_words))
        if overlap > 0:
            score = round(overlap / len(query_words), 4)
            scored.append((score, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        SearchHit(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            chunk_index=chunk.chunk_index,
            page_number=chunk.page_number,
            heading=chunk.heading,
            content=chunk.content,
            score=score,
            mode_used=mode_used,
        )
        for score, chunk in scored[: data.top_k]
    ]
