"""Users & invitations management endpoints (``/api/v1``).

Strictly admin/super_admin scoped. Uses soft deactivation and SHA-256 invitation
token hashing so secrets and password hashes are never returned.
"""

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.dependencies import CurrentUser, require_role
from app.core.errors import Conflict, Forbidden, NotFound
from app.core.security import generate_opaque_token, hash_token
from app.models.accounts import INVITE_ROLES, USER_ROLES, Invitation, User
from app.core.config import settings
from app.services.email import send_invitation_email

router = APIRouter(prefix="", tags=["users"])

RoleLiteral = Literal["super_admin", "admin", "trainer", "learner"]
InviteRoleLiteral = Literal["admin", "trainer", "learner"]


class UserRoleUpdate(BaseModel):
    role: RoleLiteral


class InvitationCreate(BaseModel):
    email: EmailStr
    role: InviteRoleLiteral = "learner"
    expires_in_days: int = Field(default=7, ge=1, le=30)


def _invite_status(inv: Invitation, now: datetime) -> str:
    if inv.accepted_at is not None:
        return "accepted"
    if inv.revoked_at is not None:
        return "revoked"
    if inv.expires_at <= now:
        return "expired"
    return "pending"


def _serialize_user(u: User) -> dict:
    return {
        "id": str(u.id),
        "email": u.email,
        "full_name": u.full_name,
        "role": u.role,
        "is_active": u.is_active,
        "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
        "created_at": u.created_at.isoformat() if u.created_at else None,
    }


def _serialize_invitation(inv: Invitation, now: datetime) -> dict:
    return {
        "id": str(inv.id),
        "email": inv.email,
        "role": inv.role,
        "status": _invite_status(inv, now),
        "invited_by": str(inv.invited_by) if inv.invited_by else None,
        "expires_at": inv.expires_at.isoformat() if inv.expires_at else None,
        "accepted_at": inv.accepted_at.isoformat() if inv.accepted_at else None,
        "revoked_at": inv.revoked_at.isoformat() if inv.revoked_at else None,
        "created_at": inv.created_at.isoformat() if inv.created_at else None,
    }


@router.get("/users")
async def list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    role: RoleLiteral | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    q: str | None = Query(default=None, max_length=200),
    _user: CurrentUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    stmt = select(User)
    if role is not None:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.email.ilike(pattern), User.full_name.ilike(pattern)))

    total = int(
        (await session.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    )
    rows = (
        await session.execute(
            stmt.order_by(User.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return {
        "items": [_serialize_user(u) for u in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.patch("/users/{user_id}/role")
async def update_user_role(
    user_id: UUID,
    body: UserRoleUpdate,
    actor: CurrentUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if body.role not in USER_ROLES:
        raise Conflict("Unsupported role.")
    target = await session.get(User, user_id)
    if target is None:
        raise NotFound("User not found.")

    if actor.role != "super_admin" and (
        target.role == "super_admin" or body.role == "super_admin"
    ):
        raise Forbidden("Only a super_admin can assign or modify super_admin roles.")

    if target.role == "super_admin" and body.role != "super_admin" and target.is_active:
        active_sa = int(
            (
                await session.execute(
                    select(func.count(User.id)).where(
                        User.role == "super_admin", User.is_active.is_(True)
                    )
                )
            ).scalar_one()
        )
        if active_sa <= 1:
            raise Conflict("Cannot demote the last active super_admin.")

    target.role = body.role
    await session.commit()
    await session.refresh(target)
    return _serialize_user(target)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_user(
    user_id: UUID,
    actor: CurrentUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> Response:
    target = await session.get(User, user_id)
    if target is None:
        raise NotFound("User not found.")
    if target.id == actor.user_id:
        raise Conflict("You cannot deactivate your own account.")
    if actor.role != "super_admin" and target.role == "super_admin":
        raise Forbidden("Only a super_admin can deactivate a super_admin account.")
    if target.role == "super_admin" and target.is_active:
        active_sa = int(
            (
                await session.execute(
                    select(func.count(User.id)).where(
                        User.role == "super_admin", User.is_active.is_(True)
                    )
                )
            ).scalar_one()
        )
        if active_sa <= 1:
            raise Conflict("Cannot deactivate the last active super_admin.")

    target.is_active = False
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/invitations")
async def list_invitations(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    q: str | None = Query(default=None, max_length=200),
    _user: CurrentUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    stmt = select(Invitation)
    if q and q.strip():
        stmt = stmt.where(Invitation.email.ilike(f"%{q.strip()}%"))

    total = int(
        (await session.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    )
    rows = (
        await session.execute(
            stmt.order_by(Invitation.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    now = datetime.now(UTC)
    return {
        "items": [_serialize_invitation(inv, now) for inv in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/invitations", status_code=status.HTTP_201_CREATED)
async def create_invitation(
    body: InvitationCreate,
    actor: CurrentUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if body.role not in INVITE_ROLES:
        raise Conflict("Unsupported invitation role.")
    clean_email = str(body.email).strip().lower()

    existing_user = (
        await session.execute(select(User).where(User.email == clean_email))
    ).scalar_one_or_none()
    if existing_user is not None:
        raise Conflict("A user with this email already exists.")

    existing_open = (
        await session.execute(
            select(Invitation).where(
                Invitation.email == clean_email,
                Invitation.accepted_at.is_(None),
                Invitation.revoked_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if existing_open is not None:
        raise Conflict("An open invitation already exists for this email.")

    raw_token = generate_opaque_token()
    now = datetime.now(UTC)
    inv = Invitation(
        email=clean_email,
        role=body.role,
        token_hash=hash_token(raw_token),
        invited_by=actor.user_id,
        expires_at=now + timedelta(days=body.expires_in_days),
    )
    session.add(inv)
    await session.commit()
    await session.refresh(inv)
    invite_path = f"/invite/{raw_token}"
    invite_url = f"{settings.frontend_url.rstrip('/')}{invite_path}"
    email_sent, email_error = await send_invitation_email(
        to_email=clean_email,
        role=body.role,
        invite_url=invite_url,
        expires_in_days=body.expires_in_days,
    )
    data = _serialize_invitation(inv, now)
    data["invite_token"] = raw_token
    data["invite_path"] = invite_path
    data["email_sent"] = email_sent
    if email_error:
        data["email_error"] = email_error
    return data


@router.delete("/invitations/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_invitation(
    invitation_id: UUID,
    _actor: CurrentUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> Response:
    inv = await session.get(Invitation, invitation_id)
    if inv is None:
        raise NotFound("Invitation not found.")
    if inv.accepted_at is not None:
        raise Conflict("Cannot revoke an already accepted invitation.")
    if inv.revoked_at is None:
        inv.revoked_at = datetime.now(UTC)
        await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
