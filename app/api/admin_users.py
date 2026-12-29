"""Admin user management and invitations: HTTP layer only (single organisation).

  GET    /users                      (admin, super_admin)
  PATCH  /users/{user_id}/role       (admin, super_admin) - admin roles: super_admin only
  DELETE /users/{user_id}            (admin, super_admin) - deactivate
  POST   /users/{user_id}/password-reset (admin, super_admin) - admin accounts: super_admin only
  POST   /invitations                (admin, super_admin) - admin role: super_admin only
  POST   /invitations/{invitation_id}/resend (admin, super_admin) - admin role: super_admin only
  GET    /invitations                (admin, super_admin)
  DELETE /invitations/{invitation_id} (admin, super_admin) - admin role: super_admin only
"""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.dependencies import CurrentUser, require_role
from app.core.rate_limit import rate_limit
from app.schemas.admin_users import (
    InvitationCreate,
    InvitationCreateResponse,
    InvitationOut,
    PasswordResetLink,
    UserOut,
    UserRoleUpdate,
)
from app.schemas.common import Page, PageParams, pagination
from app.services import admin_users as service

router = APIRouter(tags=["Admin"])
router.dependencies.append(Depends(rate_limit()))


@router.get("/users", response_model=Page[UserOut])
async def list_users(
    page: PageParams = Depends(pagination),
    role: Literal["super_admin", "admin", "trainer", "learner"] | None = Query(None),
    is_active: bool | None = Query(None),
    search: str | None = Query(None, alias="q", max_length=200),
    db: AsyncSession = Depends(get_session),
    _: CurrentUser = Depends(require_role("admin")),
) -> Page[UserOut]:
    return await service.list_users(
        db, page=page.page, page_size=page.page_size, role=role, is_active=is_active, search=search
    )


@router.patch("/users/{user_id}/role", response_model=UserOut)
async def update_user_role(
    user_id: UUID,
    body: UserRoleUpdate,
    db: AsyncSession = Depends(get_session),
    actor: CurrentUser = Depends(require_role("admin")),
) -> UserOut:
    return await service.update_user_role(db, actor, user_id, body.role)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_user(
    user_id: UUID,
    db: AsyncSession = Depends(get_session),
    actor: CurrentUser = Depends(require_role("admin")),
) -> Response:
    await service.deactivate_user(db, actor, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/users/{user_id}/password-reset", response_model=PasswordResetLink)
async def create_password_reset(
    user_id: UUID,
    db: AsyncSession = Depends(get_session),
    actor: CurrentUser = Depends(require_role("admin")),
) -> PasswordResetLink:
    return await service.create_password_reset(db, actor, user_id)


@router.post("/invitations", response_model=InvitationCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_invitation(
    body: InvitationCreate,
    db: AsyncSession = Depends(get_session),
    actor: CurrentUser = Depends(require_role("admin")),
) -> InvitationCreateResponse:
    return await service.create_invitation(db, actor, body)


@router.post("/invitations/{invitation_id}/resend", response_model=InvitationCreateResponse)
async def resend_invitation(
    invitation_id: UUID,
    db: AsyncSession = Depends(get_session),
    actor: CurrentUser = Depends(require_role("admin")),
) -> InvitationCreateResponse:
    return await service.resend_invitation(db, actor, invitation_id)


@router.get("/invitations", response_model=Page[InvitationOut])
async def list_invitations(
    page: PageParams = Depends(pagination),
    status_filter: Literal["pending", "accepted", "revoked", "expired"] | None = Query(None, alias="status"),
    search: str | None = Query(None, alias="q", max_length=200),
    db: AsyncSession = Depends(get_session),
    _: CurrentUser = Depends(require_role("admin")),
) -> Page[InvitationOut]:
    return await service.list_invitations(
        db, page=page.page, page_size=page.page_size, status_filter=status_filter, search=search
    )


@router.delete("/invitations/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_invitation(
    invitation_id: UUID,
    db: AsyncSession = Depends(get_session),
    actor: CurrentUser = Depends(require_role("admin")),
) -> Response:
    await service.revoke_invitation(db, actor, invitation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
