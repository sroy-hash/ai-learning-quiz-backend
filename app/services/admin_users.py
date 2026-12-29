"""Admin user and invitation workflows (single organisation).

Role rules (same as the reconciled Krishna branch, minus organisation scoping):
- Nobody can invite ``super_admin`` (the schema also forbids it).
- Only ``super_admin`` can invite, revoke, deactivate, promote to, or demote ``admin`` accounts.
- Admins cannot deactivate themselves or any ``super_admin``.
- The last active ``super_admin`` cannot be deactivated.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.dependencies import CurrentUser
from app.core.errors import Conflict, Forbidden, NotFound
from app.core.security import create_password_reset_token, generate_opaque_token, hash_token
from app.models.accounts import Invitation
from app.repositories import admin_users as repo
from app.repositories import auth as auth_repo
from app.schemas.admin_users import (
    InvitationCreate,
    InvitationCreateResponse,
    InvitationOut,
    PasswordResetLink,
    UserOut,
)
from app.schemas.common import Page
from app.services.email import send_invitation_email


def _status_of(invitation, now: datetime) -> str:  # noqa: ANN001
    if invitation.accepted_at is not None:
        return "accepted"
    if invitation.revoked_at is not None:
        return "revoked"
    if invitation.expires_at <= now:
        return "expired"
    return "pending"


def _to_out(invitation, now: datetime) -> InvitationOut:  # noqa: ANN001
    return InvitationOut(
        id=invitation.id,
        email=invitation.email,
        role=invitation.role,
        invited_by=invitation.invited_by,
        status=_status_of(invitation, now),
        expires_at=invitation.expires_at,
        accepted_at=invitation.accepted_at,
        accepted_user_id=invitation.accepted_user_id,
        revoked_at=invitation.revoked_at,
        created_at=invitation.created_at,
    )


async def create_invitation(db: AsyncSession, actor: CurrentUser, data: InvitationCreate) -> InvitationCreateResponse:
    if data.role == "admin" and actor.role != "super_admin":
        raise Forbidden("Only super_admin can invite admin users.")

    email = data.email.lower().strip()
    if await auth_repo.get_user_by_email(db, email) is not None:
        raise Conflict("A user with this email already exists.")

    now = datetime.now(UTC)
    open_invite = await repo.get_open_invitation_by_email(db, email)
    if open_invite is not None:
        if open_invite.expires_at > now:
            raise Conflict("An active invitation already exists for this email.")
        # Expired but still open: revoke it so the one-open-per-email index allows a new invite.
        open_invite.revoked_at = now
        await db.flush()

    raw_token = generate_opaque_token()
    try:
        invitation = await repo.create_invitation(
            db,
            email=email,
            role=data.role,
            token_hash=hash_token(raw_token),
            invited_by=actor.user_id,
            expires_at=now + timedelta(days=data.expires_in_days or settings.invitation_expire_days),
        )
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        raise Conflict("An active invitation already exists for this email.") from error

    return await _send(invitation, raw_token, data.expires_in_days or settings.invitation_expire_days, now)


async def _send(invitation: Invitation, raw_token: str, days: int, now: datetime) -> InvitationCreateResponse:
    invite_path = f"/invite/{raw_token}"
    email_sent, email_error = await send_invitation_email(
        to_email=invitation.email,
        role=invitation.role,
        invite_url=settings.frontend_url.rstrip("/") + invite_path,
        expires_in_days=days,
    )
    return InvitationCreateResponse(
        **_to_out(invitation, now).model_dump(),
        invite_token=raw_token,
        invite_path=invite_path,
        email_sent=email_sent,
        email_error=email_error,
    )


async def resend_invitation(db: AsyncSession, actor: CurrentUser, invitation_id: UUID) -> InvitationCreateResponse:
    """A new link with a new end date. The old link stops working: only its hash is stored, so it cannot be sent again."""
    invitation = await repo.get_invitation_by_id(db, invitation_id)
    if invitation is None:
        raise NotFound("Invitation not found.")
    if invitation.role == "admin" and actor.role != "super_admin":
        raise Forbidden("Only super_admin can invite admin users.")
    if invitation.accepted_at is not None or invitation.revoked_at is not None:
        raise Conflict("Only an open invitation can be sent again.")
    now, raw_token = datetime.now(UTC), generate_opaque_token()
    invitation.token_hash = hash_token(raw_token)
    invitation.expires_at = now + timedelta(days=settings.invitation_expire_days)
    await db.commit()
    return await _send(invitation, raw_token, settings.invitation_expire_days, now)


async def list_invitations(
    db: AsyncSession,
    *,
    page: int,
    page_size: int,
    status_filter: str | None = None,
    search: str | None = None,
) -> Page[InvitationOut]:
    now = datetime.now(UTC)
    rows, total = await repo.list_invitations(
        db,
        now=now,
        offset=(page - 1) * page_size,
        limit=page_size,
        status_filter=status_filter,
        search=search,
    )
    return Page(items=[_to_out(inv, now) for inv in rows], total=total, page=page, page_size=page_size)


async def revoke_invitation(db: AsyncSession, actor: CurrentUser, invitation_id: UUID) -> None:
    invitation = await repo.get_invitation_by_id(db, invitation_id)
    if invitation is None:
        raise NotFound("Invitation not found.")
    if invitation.role == "admin" and actor.role != "super_admin":
        raise Forbidden("Only super_admin can revoke admin invitations.")
    if invitation.accepted_at is not None:
        raise Conflict("Accepted invitations cannot be revoked.")
    if invitation.revoked_at is not None:
        return
    invitation.revoked_at = datetime.now(UTC)
    await db.commit()


async def list_users(
    db: AsyncSession,
    *,
    page: int,
    page_size: int,
    role: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
) -> Page[UserOut]:
    rows, total = await repo.list_users(
        db, offset=(page - 1) * page_size, limit=page_size, role=role, is_active=is_active, search=search
    )
    return Page(
        items=[UserOut.model_validate(u) for u in rows], total=total, page=page, page_size=page_size
    )


async def deactivate_user(db: AsyncSession, actor: CurrentUser, user_id: UUID) -> None:
    if user_id == actor.user_id:
        raise Conflict("You cannot deactivate your own account.")
    target = await auth_repo.get_user_by_id(db, user_id)
    if target is None:
        raise NotFound("User not found.")
    if target.role in {"admin", "super_admin"} and actor.role != "super_admin":
        raise Forbidden("Only super_admin can deactivate admin accounts.")
    if target.role == "super_admin":
        if await repo.count_active_super_admins(db) <= 1:
            raise Conflict("The last active super_admin cannot be deactivated.")
    if not target.is_active:
        return
    target.is_active = False
    await db.commit()


async def update_user_role(db: AsyncSession, actor: CurrentUser, user_id: UUID, role: str) -> UserOut:
    if user_id == actor.user_id:
        raise Conflict("You cannot change your own role.")
    target = await auth_repo.get_user_by_id(db, user_id)
    if target is None:
        raise NotFound("User not found.")
    if actor.role != "super_admin" and {target.role, role} & {"admin", "super_admin"}:
        raise Forbidden("Only super_admin can grant or change admin roles.")
    if target.role == "super_admin" and role != "super_admin" and target.is_active:
        if await repo.count_active_super_admins(db) <= 1:
            raise Conflict("The last active super_admin cannot be demoted.")
    target.role = role
    await db.commit()
    await db.refresh(target)
    return UserOut.model_validate(target)


async def create_password_reset(db: AsyncSession, actor: CurrentUser, user_id: UUID) -> PasswordResetLink:
    if user_id == actor.user_id:
        raise Conflict("Use change password for your own account.")
    target = await auth_repo.get_user_by_id(db, user_id)
    if target is None:
        raise NotFound("User not found.")
    if target.role in {"admin", "super_admin"} and actor.role != "super_admin":
        raise Forbidden("Only super_admin can reset admin passwords.")
    if not target.is_active:
        raise Conflict("This account is inactive.")
    expires_at = datetime.now(UTC) + timedelta(hours=settings.password_reset_hours)
    token = create_password_reset_token(target.id, target.password_hash, target.role)
    return PasswordResetLink(reset_token=token, reset_path=f"/reset-password/{token}", expires_at=expires_at)
