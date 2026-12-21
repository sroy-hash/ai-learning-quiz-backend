import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, require_super_admin
from app.db.dependencies import get_db
from app.schemas.common import Page
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
)
from app.services import organization_service


router = APIRouter(prefix="/organizations", tags=["Organizations"])


@router.post(
    "",
    response_model=OrganizationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_organization(
    data: OrganizationCreate,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_super_admin),
):
    return await organization_service.create_organization(db, data)


@router.get("", response_model=Page[OrganizationResponse])
async def list_organizations(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_super_admin),
):
    return await organization_service.list_organizations(db, page, page_size)


@router.get("/{organization_id}", response_model=OrganizationResponse)
async def get_organization(
    organization_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_super_admin),
):
    return await organization_service.get_organization(db, organization_id)


@router.patch("/{organization_id}", response_model=OrganizationResponse)
async def update_organization(
    organization_id: uuid.UUID,
    data: OrganizationUpdate,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_super_admin),
):
    return await organization_service.update_organization(db, organization_id, data)


@router.delete("/{organization_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_organization(
    organization_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_super_admin),
):
    await organization_service.delete_organization(db, organization_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
