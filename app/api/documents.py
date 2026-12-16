
import uuid
from pathlib import Path


from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.dependencies import get_db
from app.models.document import Document
from app.schemas.document import DocumentResponse
from app.services.storage_service import supabase, BUCKET_NAME

from sqlalchemy import select


router = APIRouter(prefix="/documents", tags=["Documents"])

ALLOWED_EXTENSIONS = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
}

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    org_id: uuid.UUID = Form(...),
    course_id: uuid.UUID = Form(...),
    topic_id: uuid.UUID | None = Form(None),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    # Validate file extension
    original_filename = file.filename or ""
    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, DOCX and TXT files are allowed.",
        )

    # Read and validate file
    content = await file.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty.",
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="File size must not exceed 10 MB.",
        )

    # Generate unique storage path
    document_id = uuid.uuid4()
    safe_filename = Path(original_filename).name
    storage_path = f"{document_id}/{safe_filename}"

    mime_type = ALLOWED_EXTENSIONS[extension]
    storage_uploaded = False

    try:
        # Upload file to Supabase Storage
        supabase.storage.from_(BUCKET_NAME).upload(
            path=storage_path,
            file=content,
            file_options={
                "content-type": mime_type,
                "upsert": "false",
            },
        )

        storage_uploaded = True

        # Create database metadata record
        document = Document(
            id=document_id,
            org_id=org_id,
            course_id=course_id,
            topic_id=topic_id,
            filename=safe_filename,
            mime_type=mime_type,
            size_bytes=len(content),
            storage_path=storage_path,
            status="uploaded",
        )

        db.add(document)
        await db.commit()
        await db.refresh(document)

        return document

    except Exception as e:
        print("DOCUMENT UPLOAD ERROR:", repr(e))
        await db.rollback()

        # Remove uploaded file if database operation fails
        if storage_uploaded:
            try:
                supabase.storage.from_(BUCKET_NAME).remove(
                    [storage_path]
                )
            except Exception:
                pass

        raise HTTPException(
            status_code=500,
            detail="Document upload failed. Please try again.",
        )

    
@router.get("/", response_model=list[DocumentResponse])
async def list_documents(
    org_id: uuid.UUID,
    course_id: uuid.UUID | None = None,
    topic_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
):
    query = select(Document).where(Document.org_id == org_id)

    if course_id:
        query = query.where(Document.course_id == course_id)

    if topic_id:
        query = query.where(Document.topic_id == topic_id)

    query = query.order_by(Document.created_at.desc())

    result = await db.execute(query)

    return result.scalars().all()

@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )

    document = result.scalar_one_or_none()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    return document

@router.delete("/{document_id}")
async def delete_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )

    document = result.scalar_one_or_none()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    try:
        # Delete the file from Supabase Storage
        supabase.storage.from_(BUCKET_NAME).remove(
            [document.storage_path]
        )

        # Delete metadata from PostgreSQL
        await db.delete(document)
        await db.commit()

        return {"message": "Document deleted successfully."}

    except Exception:
        await db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Document deletion failed.",
        )