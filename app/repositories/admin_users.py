"""Admin user and invitation queries (single organisation, no tenant scoping)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.accounts import Invitation, User


async def get_invitation_by_id(db: AsyncSession, invitation_id: UUID) -> Invitation | None:
    result = await db.execute(select(Invitation).where(Invitation.id == invitation_id))
    return result.scalar_one_or_none()


async def get_open_invitation_by_email(db: AsyncSession, email: str) -> Invitation | None:
    result = await db.execute(
        select(Invitation).where(
            Invitation.email == email,
            Invitation.accepted_at.is_(None),
            Invitation.revoked_at.is_(None),
        )
    )
    return result.scalar_one_or_none()


async def create_invitation(
    db: AsyncSession,
    *,
    email: str,
    role: str,
    token_hash: str,
    invited_by: UUID,
    expires_at: datetime,
) -> Invitation:
    invitation = Invitation(
        email=email,
        role=role,
        token_hash=token_hash,
        invited_by=invited_by,
        expires_at=expires_at,
    )
    db.add(invitation)
    await db.flush()
    await db.refresh(invitation)
    return invitation


def _status_clause(status_filter: str, now: datetime):  # noqa: ANN202 - SQLAlchemy expression
    if status_filter == "accepted":
        return Invitation.accepted_at.is_not(None)
    if status_filter == "revoked":
        return Invitation.revoked_at.is_not(None)
    if status_filter == "pending":
        return (
            Invitation.accepted_at.is_(None)
            & Invitation.revoked_at.is_(None)
            & (Invitation.expires_at > now)
        )
    if status_filter == "expired":
        return (
            Invitation.accepted_at.is_(None)
            & Invitation.revoked_at.is_(None)
            & (Invitation.expires_at <= now)
        )
    raise ValueError(f"Unknown invitation status filter: {status_filter}")


async def list_invitations(
    db: AsyncSession,
    *,
    now: datetime,
    offset: int,
    limit: int,
    status_filter: str | None = None,
    search: str | None = None,
) -> tuple[list[Invitation], int]:
    query = select(Invitation)
    if status_filter:
        query = query.where(_status_clause(status_filter, now))
    if search:
        query = query.where(Invitation.email.ilike(f"%{search.strip().lower()}%"))
    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    rows = await db.execute(
        query.order_by(Invitation.created_at.desc(), Invitation.id).offset(offset).limit(limit)
    )
    return list(rows.scalars().all()), total


async def list_users(
    db: AsyncSession,
    *,
    offset: int,
    limit: int,
    role: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
) -> tuple[list[User], int]:
    query = select(User)
    if role:
        query = query.where(User.role == role)
    if is_active is not None:
        query = query.where(User.is_active == is_active)
    if search:
        term = f"%{search.strip().lower()}%"
        query = query.where(or_(User.email.ilike(term), User.full_name.ilike(term)))
    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    rows = await db.execute(query.order_by(User.created_at, User.id).offset(offset).limit(limit))
    return list(rows.scalars().all()), total


async def count_active_super_admins(db: AsyncSession) -> int:
    result = await db.execute(
        select(func.count()).select_from(User).where(User.role == "super_admin", User.is_active.is_(True))
    )
    return result.scalar_one()
