import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import bad_request, conflict, forbidden, not_found
from app.core.rbac import CurrentUser
from app.core.security import generate_opaque_token, hash_password, hash_token
from app.models.auth_tokens import Invitation
from app.repositories.invitation_repository import (
    create_invitation_record,
    get_invitation_by_id,
    get_invitation_by_token_hash,
    get_open_invitation_by_email,
    list_invitations_paginated,
    mark_invitation_accepted,
    revoke_invitation_record,
)
from app.repositories.organization_repository import get_organization_by_id
from app.repositories.user_repository import create_user, get_user_by_email, get_user_by_id
from app.schemas.auth import AcceptInviteRequest, AuthResponse, UserAuthOut
from app.schemas.common import Page
from app.schemas.user import (
    InvitationCreate,
    InvitationCreateResponse,
    InvitationOut,
)
from app.services.auth_service import issue_token_pair, resolve_default_organization
from app.services.email_service import send_invitation_email


def _derive_status(invitation: Invitation, now: datetime | None = None) -> str:
    current = now or datetime.now(timezone.utc)
    if invitation.accepted_at is not None:
        return "accepted"
    if invitation.revoked_at is not None:
        return "revoked"
    if invitation.expires_at <= current:
        return "expired"
    return "pending"


def _to_invitation_out(invitation: Invitation, now: datetime | None = None) -> InvitationOut:
    return InvitationOut(
        id=invitation.id,
        email=invitation.email,
        role=invitation.role,
        invited_by=invitation.invited_by,
        status=_derive_status(invitation, now),
        expires_at=invitation.expires_at,
        accepted_at=invitation.accepted_at,
        accepted_user_id=invitation.accepted_user_id,
        revoked_at=invitation.revoked_at,
        created_at=invitation.created_at,
    )


async def create_invitation(
    db: AsyncSession,
    data: InvitationCreate,
    current_user: CurrentUser,
) -> InvitationCreateResponse:
    """
    Create a secure, time-limited invitation.
    - Stores only the SHA-256 token hash in DB (never raw token).
    - Prevents inviting super_admin; only super_admin can invite admin.
    - Prevents duplicate active invitations and invitations for existing users.
    - Delivers email via SMTP or logs safe dev fallback honestly.
    """
    if data.role == "super_admin":
        raise forbidden("Inviting super_admin users is not allowed.")
    if data.role == "admin" and not current_user.is_super_admin:
        raise forbidden("Only super_admin can invite admin users.")

    existing_user = await get_user_by_email(db, data.email)
    if existing_user is not None:
        raise conflict("A user with this email already exists.")

    now = datetime.now(timezone.utc)
    open_invite = await get_open_invitation_by_email(db, data.email)
    if open_invite is not None:
        if open_invite.expires_at > now:
            raise conflict("An active invitation already exists for this email.")
        # Cleanly revoke expired open invitation so the partial unique index allows re-inviting
        await revoke_invitation_record(db, open_invite, revoked_at=now, commit=False)

    # Resolve organisation name for the invitation email (from inviter's org or default Nisum)
    org_name = settings.DEFAULT_ORGANIZATION_NAME
    if current_user.organisation is not None:
        inviter_org = await get_organization_by_id(db, current_user.organisation)
        if inviter_org is not None:
            org_name = inviter_org.name

    raw_token = generate_opaque_token(32)
    token_hash = hash_token(raw_token)
    expires_at = now + timedelta(days=settings.INVITATION_EXPIRE_DAYS)

    try:
        invitation = await create_invitation_record(
            db=db,
            email=data.email,
            role=data.role,
            token_hash=token_hash,
            invited_by=current_user.id,
            expires_at=expires_at,
            commit=True,
        )
    except IntegrityError as error:
        await db.rollback()
        raise conflict("An active invitation already exists for this email.") from error

    delivery = await send_invitation_email(
        recipient_email=invitation.email,
        role=invitation.role,
        raw_token=raw_token,
        organisation_name=org_name,
    )

    base = _to_invitation_out(invitation, now)
    return InvitationCreateResponse(
        **base.model_dump(),
        email_sent=delivery.sent,
        delivery_mode=delivery.mode,
        message=delivery.message,
    )


async def list_invitations(
    db: AsyncSession,
    current_user: CurrentUser,
    page: int = 1,
    page_size: int = 20,
    status_filter: str | None = None,
    search: str | None = None,
) -> Page[InvitationOut]:
    """
    List invitations with organisation scoping:
    - super_admin: sees all invitations across organisations.
    - admin: sees invitations created by users in their own organisation.
    """
    scoped_org = None if current_user.is_super_admin else current_user.organisation
    rows, total = await list_invitations_paginated(
        db=db,
        page=page,
        page_size=page_size,
        organisation_id=scoped_org,
        status_filter=status_filter,
        search=search,
    )
    now = datetime.now(timezone.utc)
    return Page(
        items=[_to_invitation_out(inv, now) for inv in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


async def revoke_invitation(
    db: AsyncSession,
    invitation_id: uuid.UUID,
    current_user: CurrentUser,
) -> None:
    """Revoke a pending invitation (with organisation check for non-super_admin)."""
    invitation = await get_invitation_by_id(db, invitation_id)
    if invitation is None:
        raise not_found("Invitation not found.")

    if not current_user.is_super_admin:
        if invitation.invited_by is None:
            raise not_found("Invitation not found.")
        inviter = await get_user_by_id(db, invitation.invited_by)
        if inviter is None or inviter.organisation != current_user.organisation:
            raise not_found("Invitation not found.")

    if invitation.accepted_at is not None:
        raise conflict("Accepted invitations cannot be revoked.")

    if invitation.revoked_at is not None:
        return

    await revoke_invitation_record(db, invitation, revoked_at=datetime.now(timezone.utc), commit=True)


async def accept_invitation(
    db: AsyncSession,
    data: AcceptInviteRequest,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> AuthResponse:
    """
    Accept a valid invitation token:
    - Validates token hash, expiry, revocation, and prior acceptance atomically.
    - If client optionally provides email, verifies it matches the invited email.
    - Always uses the server-stored invited role (never client-submitted role).
    - Links the new user to the inviter's organisation, defaulting to Nisum.
    """
    now = datetime.now(timezone.utc)
    token_hash = hash_token(data.token)
    invitation = await get_invitation_by_token_hash(db, token_hash, for_update=True)

    if invitation is None:
        raise bad_request("Invalid invitation token.")
    if invitation.revoked_at is not None:
        raise bad_request("This invitation has been revoked.")
    if invitation.accepted_at is not None:
        raise conflict("This invitation has already been accepted.")
    if invitation.expires_at <= now:
        raise bad_request("This invitation has expired.")
    if data.email is not None and data.email.strip().lower() != invitation.email:
        raise bad_request("The provided email does not match this invitation.")

    existing_user = await get_user_by_email(db, invitation.email)
    if existing_user is not None:
        raise conflict("An account with this email already exists.")

    # Resolve organisation: inviter's organisation when available, otherwise Nisum default
    org_id: uuid.UUID | None = None
    if invitation.invited_by is not None:
        inviter = await get_user_by_id(db, invitation.invited_by)
        if inviter is not None:
            org_id = inviter.organisation
    if org_id is None:
        org_id = (await resolve_default_organization(db)).id

    hashed_pw = hash_password(data.password)
    try:
        user = await create_user(
            db=db,
            full_name=data.full_name,
            email=invitation.email,
            password_hash=hashed_pw,
            organisation=org_id,
            role=invitation.role,  # Always taken from server invitation record
            commit=False,
        )
        await mark_invitation_accepted(
            db=db,
            invitation=invitation,
            accepted_user_id=user.id,
            accepted_at=now,
            commit=False,
        )
        access_token, raw_refresh, _token_id = await issue_token_pair(
            db=db,
            user=user,
            user_agent=user_agent,
            ip_address=ip_address,
            commit=False,
        )
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        raise conflict("An account with this email already exists.") from error

    return AuthResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserAuthOut.model_validate(user),
    )
