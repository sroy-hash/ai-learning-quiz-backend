import uuid
from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth_tokens import Invitation
from app.models.reference import User


async def create_invitation_record(
    db: AsyncSession,
    email: str,
    role: str,
    token_hash: str,
    invited_by: uuid.UUID | None,
    expires_at: datetime,
    commit: bool = True,
) -> Invitation:
    invitation = Invitation(
        email=email.strip().lower(),
        role=role,
        token_hash=token_hash,
        invited_by=invited_by,
        expires_at=expires_at,
    )
    db.add(invitation)
    if commit:
        await db.commit()
        await db.refresh(invitation)
    else:
        await db.flush()
    return invitation


async def get_invitation_by_id(
    db: AsyncSession,
    invitation_id: uuid.UUID,
) -> Invitation | None:
    result = await db.execute(select(Invitation).where(Invitation.id == invitation_id))
    return result.scalar_one_or_none()


async def get_invitation_by_token_hash(
    db: AsyncSession,
    token_hash: str,
    for_update: bool = False,
) -> Invitation | None:
    stmt = select(Invitation).where(Invitation.token_hash == token_hash)
    if for_update:
        stmt = stmt.with_for_update()
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_open_invitation_by_email(
    db: AsyncSession,
    email: str,
) -> Invitation | None:
    normalized = email.strip().lower()
    result = await db.execute(
        select(Invitation).where(
            Invitation.email == normalized,
            Invitation.accepted_at.is_(None),
            Invitation.revoked_at.is_(None),
        )
    )
    return result.scalar_one_or_none()


async def list_invitations_paginated(
    db: AsyncSession,
    page: int,
    page_size: int,
    organisation_id: uuid.UUID | None = None,
    status_filter: str | None = None,
    search: str | None = None,
) -> tuple[list[Invitation], int]:
    now = datetime.now(timezone.utc)
    filters = []

    if organisation_id is not None:
        inviter_ids = select(User.id).where(User.organisation == organisation_id)
        filters.append(Invitation.invited_by.in_(inviter_ids))

    if status_filter == "pending":
        filters.append(Invitation.accepted_at.is_(None))
        filters.append(Invitation.revoked_at.is_(None))
        filters.append(Invitation.expires_at > now)
    elif status_filter == "expired":
        filters.append(Invitation.accepted_at.is_(None))
        filters.append(Invitation.revoked_at.is_(None))
        filters.append(Invitation.expires_at <= now)
    elif status_filter == "accepted":
        filters.append(Invitation.accepted_at.is_not(None))
    elif status_filter == "revoked":
        filters.append(Invitation.revoked_at.is_not(None))

    if search:
        pattern = f"%{search.strip().lower()}%"
        filters.append(or_(func.lower(Invitation.email).like(pattern)))

    count_stmt = select(func.count(Invitation.id))
    data_stmt = select(Invitation)
    if filters:
        count_stmt = count_stmt.where(*filters)
        data_stmt = data_stmt.where(*filters)

    total = int((await db.execute(count_stmt)).scalar_one())
    offset = (page - 1) * page_size
    rows = (
        await db.execute(
            data_stmt.order_by(Invitation.created_at.desc()).offset(offset).limit(page_size)
        )
    ).scalars().all()
    return list(rows), total


async def revoke_invitation_record(
    db: AsyncSession,
    invitation: Invitation,
    revoked_at: datetime,
    commit: bool = True,
) -> Invitation:
    invitation.revoked_at = revoked_at
    if commit:
        await db.commit()
        await db.refresh(invitation)
    else:
        await db.flush()
    return invitation


async def mark_invitation_accepted(
    db: AsyncSession,
    invitation: Invitation,
    accepted_user_id: uuid.UUID,
    accepted_at: datetime,
    commit: bool = True,
) -> Invitation:
    invitation.accepted_at = accepted_at
    invitation.accepted_user_id = accepted_user_id
    if commit:
        await db.commit()
        await db.refresh(invitation)
    else:
        await db.flush()
    return invitation
