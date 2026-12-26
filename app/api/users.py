import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.rate_limit import rate_limit_dependency
from app.core.rbac import CurrentUser, require_admin
from app.db.dependencies import get_db
from app.schemas.auth import UserRole
from app.schemas.common import Page
from app.schemas.user import (
    InvitationCreate,
    InvitationCreateResponse,
    InvitationOut,
    InvitationStatus,
    UserOut,
)
from app.services import invitation_service, user_service


router = APIRouter()

_invite_create_rate_limit = rate_limit_dependency(
    "invite_create",
    lambda: settings.RATE_LIMIT_INVITE_PER_MINUTE,
)


@router.get("/users", response_model=Page[UserOut], tags=["Users"])
async def list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    role: UserRole | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    q: str | None = Query(default=None, max_length=200),
    organisation: uuid.UUID | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_admin),
):
    return await user_service.list_users(
        db=db,
        current_user=current_user,
        page=page,
        page_size=page_size,
        role=role,
        is_active=is_active,
        search=q,
        organisation=organisation,
    )


@router.delete(
    "/users/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Users"],
)
async def deactivate_user(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_admin),
):
    await user_service.deactivate_user(db, user_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/invitations",
    response_model=InvitationCreateResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_invite_create_rate_limit)],
    tags=["Invitations"],
)
async def create_invitation(
    data: InvitationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_admin),
):
    return await invitation_service.create_invitation(db, data, current_user)


@router.get("/invitations", response_model=Page[InvitationOut], tags=["Invitations"])
async def list_invitations(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status_filter: InvitationStatus | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None, max_length=200),
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_admin),
):
    return await invitation_service.list_invitations(
        db=db,
        current_user=current_user,
        page=page,
        page_size=page_size,
        status_filter=status_filter,
        search=q,
    )


@router.delete(
    "/invitations/{invitation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Invitations"],
)
async def revoke_invitation(
    invitation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_admin),
):
    await invitation_service.revoke_invitation(db, invitation_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
