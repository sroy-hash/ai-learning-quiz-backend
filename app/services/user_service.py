import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import conflict, forbidden, not_found
from app.core.rbac import CurrentUser
from app.repositories.auth_token_repository import revoke_all_user_refresh_tokens
from app.repositories.user_repository import (
    count_active_admins,
    count_active_super_admins,
    deactivate_user_record,
    get_user_by_id,
    list_users_paginated,
)
from app.schemas.common import Page
from app.schemas.user import UserOut


async def list_users(
    db: AsyncSession,
    current_user: CurrentUser,
    page: int = 1,
    page_size: int = 20,
    role: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
    organisation: uuid.UUID | None = None,
) -> Page[UserOut]:
    """
    List users with strict organisation scoping:
    - super_admin: sees all organisations (optional organisation filter).
    - admin: restricted strictly to their own organisation.
    """
    if current_user.is_super_admin:
        scoped_org = organisation
    else:
        if organisation is not None and organisation != current_user.organisation:
            raise forbidden("You cannot access users from another organization.")
        scoped_org = current_user.organisation

    rows, total = await list_users_paginated(
        db=db,
        page=page,
        page_size=page_size,
        organisation_id=scoped_org,
        role=role,
        is_active=is_active,
        search=search,
    )

    items = [
        UserOut(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
            role=user.role,
            is_active=user.is_active,
            organisation=user.organisation,
            organisation_name=org_name,
            last_login_at=user.last_login_at,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )
        for user, org_name in rows
    ]
    return Page(items=items, total=total, page=page, page_size=page_size)


async def deactivate_user(
    db: AsyncSession,
    target_user_id: uuid.UUID,
    current_user: CurrentUser,
) -> None:
    """
    Soft-delete (deactivate) a user account and revoke all active refresh tokens.
    Preserves all learning history and foreign-key relationships.
    """
    target = await get_user_by_id(db, target_user_id)
    if target is None:
        raise not_found("User not found.")

    if not current_user.is_super_admin and target.organisation != current_user.organisation:
        raise not_found("User not found.")

    if target.role == "super_admin" and not current_user.is_super_admin:
        raise forbidden("Only super_admin can deactivate a super_admin account.")

    if target.is_active:
        if target.role == "super_admin":
            active_super_admins = await count_active_super_admins(db)
            if active_super_admins <= 1:
                raise conflict("Cannot deactivate the last active super_admin.")

        if target.role in ("super_admin", "admin"):
            active_admins = await count_active_admins(db)
            if active_admins <= 1:
                raise conflict("Cannot deactivate the last active admin.")

    now = datetime.now(timezone.utc)
    await deactivate_user_record(db, target, commit=False)
    await revoke_all_user_refresh_tokens(db, target.id, revoked_at=now, commit=False)
    await db.commit()
