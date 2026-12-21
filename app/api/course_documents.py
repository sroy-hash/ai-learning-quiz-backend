import uuid

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, require_staff
from app.db.dependencies import get_db
from app.schemas.common import Page
from app.schemas.document import (
    ChunkOut,
    DocumentResponse,
    DocumentUploadOut,
    SearchHit,
    SearchRequest,
)
from app.services import course_document_service


router = APIRouter(tags=["Documents"])


@router.post(
    "/courses/{course_id}/documents",
    response_model=DocumentUploadOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_course_document(
    course_id: uuid.UUID,
    file: UploadFile = File(...),
    topic_id: uuid.UUID | None = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    return await course_document_service.upload_course_document_with_job(
        db=db,
        course_id=course_id,
        file=file,
        topic_id=topic_id,
        current_user=current_user,
    )


@router.get("/courses/{course_id}/documents", response_model=Page[DocumentResponse])
async def list_course_documents(
    course_id: uuid.UUID,
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await course_document_service.get_course_documents(
        db, course_id, status_filter, page, page_size, _current_user
    )


@router.get("/documents/{document_id}/chunks", response_model=Page[ChunkOut])
async def list_document_chunks(
    document_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await course_document_service.get_document_chunks(
        db, document_id, page, page_size, _current_user
    )


@router.post("/courses/{course_id}/search", response_model=list[SearchHit])
async def search_course_documents(
    course_id: uuid.UUID,
    data: SearchRequest,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await course_document_service.search_course_chunks(db, course_id, data, _current_user)
