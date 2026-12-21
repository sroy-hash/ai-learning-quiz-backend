import asyncio
import hashlib
import logging
import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import (
    CurrentUser,
    ensure_course_access,
    get_accessible_course_ids_for_user,
    require_staff,
)
from app.db.dependencies import get_db
from app.models.document import Document
from app.schemas.document import (
    DocumentListResponse,
    DocumentResponse,
    DocumentStatusResponse,
)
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

router = APIRouter(prefix="/documents", tags=["Documents"])

ALLOWED_EXTENSIONS = {
    ".pdf": PDF_MIME_TYPE,
    ".docx": DOCX_MIME_TYPE,
    ".txt": TXT_MIME_TYPE,
    ".md": MD_MIME_TYPE,
}

# 25 MB limit (matches DB check constraint: size_bytes <= 26214400)
MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024


def raise_api_error(
    status_code: int,
    code: str,
    message: str,
    details: list[str] | None = None,
):
    """Raise an HTTPException matching the project error response shape."""
    if details is None:
        details = []

    raise HTTPException(
        status_code=status_code,
        detail={
            "error": {
                "code": code,
                "message": message,
                "details": details,
            }
        },
    )


def get_integrity_error_response(error: IntegrityError) -> tuple[int, str, str]:
    """Convert a database IntegrityError into a clear HTTP status, code, and message."""
    error_text = str(error.orig) if error.orig is not None else str(error)

    if "documents_course_id_content_hash_key" in error_text:
        return (
            status.HTTP_409_CONFLICT,
            "conflict",
            "This document has already been uploaded to this course.",
        )

    if "documents_course_id_fkey" in error_text:
        return (
            status.HTTP_400_BAD_REQUEST,
            "bad_request",
            "The specified course_id does not exist.",
        )

    if "documents_topic_id_course_id_fkey" in error_text:
        return (
            status.HTTP_400_BAD_REQUEST,
            "bad_request",
            "The specified topic_id does not belong to this course.",
        )

    if "documents_uploaded_by_fkey" in error_text:
        return (
            status.HTTP_400_BAD_REQUEST,
            "bad_request",
            "The specified uploaded_by user does not exist.",
        )

    if "documents_size_bytes_check" in error_text:
        return (
            status.HTTP_413_CONTENT_TOO_LARGE,
            "file_too_large",
            "File size must be between 1 byte and 25 MB.",
        )

    return (
        status.HTTP_400_BAD_REQUEST,
        "bad_request",
        "Document data violates a database constraint.",
    )


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    course_id: uuid.UUID = Form(...),
    topic_id: uuid.UUID | None = Form(None),
    uploaded_by: uuid.UUID | None = Form(None),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    await ensure_course_access(db, course_id, current_user)
    original_filename = file.filename or ""
    safe_filename = Path(original_filename).name.strip()

    if not safe_filename:
        raise_api_error(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="bad_request",
            message="File name is required.",
        )

    extension = Path(safe_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise_api_error(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            code="unsupported_file_type",
            message="Only PDF, DOCX, TXT, and MD files are allowed.",
        )

    content = await file.read()

    if not content:
        raise_api_error(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="bad_request",
            message="Uploaded file is empty.",
        )

    if len(content) > MAX_FILE_SIZE_BYTES:
        raise_api_error(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            code="file_too_large",
            message="File size must not exceed 25 MB.",
        )

    content_hash = hashlib.sha256(content).hexdigest()

    # Check for duplicate file in the same course before uploading to storage
    existing_result = await db.execute(
        select(Document.id).where(
            Document.course_id == course_id,
            Document.content_hash == content_hash,
        )
    )
    existing_document_id = existing_result.scalar_one_or_none()

    if existing_document_id is not None:
        raise_api_error(
            status_code=status.HTTP_409_CONFLICT,
            code="conflict",
            message="This document has already been uploaded to this course.",
        )

    # Generate a safe UUID-based storage path instead of using the user's filename
    document_id = uuid.uuid4()
    storage_path = f"{document_id}{extension}"
    mime_type = ALLOWED_EXTENSIONS[extension]
    storage_uploaded = False

    try:
        await asyncio.to_thread(
            upload_file_to_storage,
            storage_path,
            content,
            mime_type,
        )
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
            uploaded_by=uploaded_by,
        )

        db.add(document)
        await db.commit()
        await db.refresh(document)

        return document

    except IntegrityError as error:
        await db.rollback()

        if storage_uploaded:
            try:
                await asyncio.to_thread(delete_file_from_storage, storage_path)
            except Exception:
                logger.exception(
                    "Failed to clean up storage file after IntegrityError: %s",
                    storage_path,
                )

        status_code, code, message = get_integrity_error_response(error)
        raise_api_error(
            status_code=status_code,
            code=code,
            message=message,
        )

    except HTTPException:
        raise

    except Exception:
        logger.exception("Document upload failed.")
        await db.rollback()

        if storage_uploaded:
            try:
                await asyncio.to_thread(delete_file_from_storage, storage_path)
            except Exception:
                logger.exception(
                    "Failed to clean up storage file after upload failure: %s",
                    storage_path,
                )

        raise_api_error(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="internal_error",
            message="Document upload failed. Please try again.",
        )


@router.get("/", response_model=DocumentListResponse)
async def list_documents(
    course_id: uuid.UUID | None = None,
    topic_id: uuid.UUID | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    if status_filter is not None and status_filter not in VALID_DOCUMENT_STATUSES:
        raise_api_error(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="bad_request",
            message=(
                f"Invalid status filter. Allowed values: "
                f"{', '.join(VALID_DOCUMENT_STATUSES)}."
            ),
        )

    filters = []

    if course_id is not None:
        await ensure_course_access(db, course_id, current_user)
        filters.append(Document.course_id == course_id)
    else:
        allowed_course_ids = await get_accessible_course_ids_for_user(db, current_user)
        if allowed_course_ids is not None:
            if not allowed_course_ids:
                return DocumentListResponse(items=[], total=0, page=page, page_size=page_size)
            filters.append(Document.course_id.in_(allowed_course_ids))

    if topic_id is not None:
        filters.append(Document.topic_id == topic_id)

    if status_filter is not None:
        filters.append(Document.status == status_filter)

    count_query = select(func.count(Document.id))
    for condition in filters:
        count_query = count_query.where(condition)

    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    offset = (page - 1) * page_size

    list_query = select(Document)
    for condition in filters:
        list_query = list_query.where(condition)

    list_query = list_query.order_by(Document.created_at.desc())
    list_query = list_query.offset(offset).limit(page_size)

    result = await db.execute(list_query)
    items = result.scalars().all()

    return DocumentListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    document = result.scalar_one_or_none()

    if document is None:
        raise_api_error(
            status_code=status.HTTP_404_NOT_FOUND,
            code="not_found",
            message="Document not found.",
        )

    await ensure_course_access(db, document.course_id, current_user, message="Document not found.")
    return document


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    document = result.scalar_one_or_none()

    if document is None:
        raise_api_error(
            status_code=status.HTTP_404_NOT_FOUND,
            code="not_found",
            message="Document not found.",
        )

    await ensure_course_access(db, document.course_id, current_user, message="Document not found.")
    return document


@router.post("/{document_id}/retry", response_model=DocumentStatusResponse)
async def retry_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    document = result.scalar_one_or_none()

    if document is None:
        raise_api_error(
            status_code=status.HTTP_404_NOT_FOUND,
            code="not_found",
            message="Document not found.",
        )

    await ensure_course_access(db, document.course_id, current_user, message="Document not found.")
    if document.status != "failed":
        raise_api_error(
            status_code=status.HTTP_409_CONFLICT,
            code="conflict",
            message="Only documents with status 'failed' can be retried.",
        )

    try:
        document.status = "uploaded"
        document.error_message = None
        document.page_count = None
        document.chunk_count = 0

        # Queue a new ingest job so job_worker picks up the retried document
        job = await enqueue_job(
            db=db,
            job_type="ingest",
            payload={"document_id": str(document.id)},
            course_id=document.course_id,
            created_by=current_user.id,
            commit=False,
        )

        await db.commit()
        await db.refresh(document)
        return DocumentStatusResponse(
            id=document.id,
            status=document.status,
            error_message=document.error_message,
            page_count=document.page_count,
            chunk_count=document.chunk_count,
            updated_at=document.updated_at,
            job_id=job.id,
        )

    except Exception:
        await db.rollback()
        logger.exception("Failed to retry document: %s", document_id)
        raise_api_error(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="internal_error",
            message="Could not reset document for retry.",
        )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    document = result.scalar_one_or_none()

    if document is None:
        raise_api_error(
            status_code=status.HTTP_404_NOT_FOUND,
            code="not_found",
            message="Document not found.",
        )

    await ensure_course_access(db, document.course_id, current_user, message="Document not found.")
    storage_path = document.storage_path

    # Delete DB record first so the file is not lost if the DB delete fails
    try:
        await db.delete(document)
        await db.commit()
    except Exception:
        logger.exception("Database deletion failed for document: %s", document_id)
        await db.rollback()
        raise_api_error(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="internal_error",
            message="Document deletion failed.",
        )

    # Remove the stored file after DB commit succeeds
    try:
        await asyncio.to_thread(delete_file_from_storage, storage_path)
    except Exception:
        logger.exception(
            "Document DB row deleted, but storage file cleanup failed: %s",
            storage_path,
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)
