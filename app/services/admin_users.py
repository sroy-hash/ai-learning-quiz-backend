"""Admin user and invitation workflows (single organisation).

Role rules (same as the reconciled Krishna branch, minus organisation scoping):
- Nobody can invite ``super_admin`` (the schema also forbids it).
- Only ``super_admin`` can invite, revoke, or deactivate ``admin`` accounts.
- Admins cannot deactivate themselves or any ``super_admin``.
- The last active ``super_admin`` cannot be deactivated.
"""

import sys
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.dependencies import CurrentUser
from app.core.errors import Conflict, Forbidden, NotFound
from app.core.security import generate_opaque_token, hash_token
from app.repositories import admin_users as repo
from app.repositories import auth as auth_repo
from app.schemas.admin_users import (
    InvitationCreate,
    InvitationCreateResponse,
    InvitationOut,
    UserOut,
)
from app.schemas.common import Page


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


def _deliver_invitation(email: str, role: str, raw_token: str) -> tuple[bool, str, str]:
    """Return (sent, mode, message).

    No SMTP is configured in this repo yet. In the dev environment the raw
    token is printed to the server console so a tester can accept the invitation;
    it is never returned in an API response.
    """
    if settings.is_local_dev:
        # The JSON log formatter drops message text by design, so print to the dev console instead.
        print(f"DEV invitation for {email} (role={role}) token={raw_token}", file=sys.stderr, flush=True)
        return False, "console", "No email provider configured; the dev server console shows the invitation token."
    return False, "not_configured", "No email provider configured; the invitation was created but not sent."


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
            expires_at=now + timedelta(days=settings.invitation_expire_days),
        )
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        raise Conflict("An active invitation already exists for this email.") from error

    sent, mode, message = _deliver_invitation(email, data.role, raw_token)
    base = _to_out(invitation, now)
    return InvitationCreateResponse(**base.model_dump(), email_sent=sent, delivery_mode=mode, message=message)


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
    search: str | None = None,
) -> Page[UserOut]:
    rows, total = await repo.list_users(
        db, offset=(page - 1) * page_size, limit=page_size, role=role, search=search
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
