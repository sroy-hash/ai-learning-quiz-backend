"""Documents: HTTP layer only (no database access, no business rules).

Owner: B2
Responsibility: Upload, validation, file storage, status, retry, delete, chunk listing, search debug endpoint
Endpoints (Backend Team Guide, API specification):
  POST /courses/{course_id}/documents (A,T)
  GET /courses/{course_id}/documents (A,T)
  GET /documents/{document_id} (A,T)
  POST /documents/{document_id}/retry (A,T)
  DELETE /documents/{document_id} (A,T)
  GET /documents/{document_id}/chunks (A,T)
  POST /courses/{course_id}/search (A,T)
"""

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.dependencies import CurrentUser, require_role
from app.core.rate_limit import rate_limit
from app.schemas.common import Page, PageParams, pagination
from app.schemas.documents import (
    ChunkOut,
    DocumentOut,
    DocumentStatus,
    DocumentUploadOut,
    JobAccepted,
    SearchHit,
    SearchRequest,
)
from app.services import documents as service

router = APIRouter(prefix="", tags=["documents"])
router.dependencies.append(Depends(rate_limit()))
staff = require_role("trainer")
ai_limit = Depends(rate_limit("ai"))


@router.post(
    "/courses/{course_id}/documents", response_model=DocumentUploadOut, status_code=202, dependencies=[ai_limit]
)
async def upload(
    course_id: UUID,
    file: UploadFile = File(...),
    topic_id: UUID | None = Form(None),
    user: CurrentUser = Depends(staff),
    db: AsyncSession = Depends(get_session),
):
    return await service.upload(db, user, course_id, file, topic_id)


@router.get("/courses/{course_id}/documents", response_model=Page[DocumentOut])
async def list_documents(
    course_id: UUID,
    status: DocumentStatus | None = Query(None),
    p: PageParams = Depends(pagination),
    user: CurrentUser = Depends(staff),
    db: AsyncSession = Depends(get_session),
):
    return await service.list_documents(db, user, course_id, status, p)


@router.get("/documents/{document_id}", response_model=DocumentOut)
async def get_document(document_id: UUID, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)):
    return await service.get_document(db, user, document_id)


@router.post("/documents/{document_id}/retry", response_model=JobAccepted, status_code=202, dependencies=[ai_limit])
async def retry(document_id: UUID, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)):
    return await service.retry(db, user, document_id)


@router.delete("/documents/{document_id}", status_code=204)
async def delete_document(
    document_id: UUID, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)
):
    await service.delete_document(db, user, document_id)


@router.get("/documents/{document_id}/chunks", response_model=Page[ChunkOut])
async def list_chunks(
    document_id: UUID,
    p: PageParams = Depends(pagination),
    user: CurrentUser = Depends(staff),
    db: AsyncSession = Depends(get_session),
):
    return await service.list_chunks(db, user, document_id, p)


@router.post("/courses/{course_id}/search", response_model=list[SearchHit], dependencies=[ai_limit])
async def search(
    course_id: UUID, body: SearchRequest, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)
):
    return await service.search(db, user, course_id, body)
