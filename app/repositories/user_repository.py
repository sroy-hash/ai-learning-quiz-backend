import uuid
from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization
from app.models.reference import User


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    normalized = email.strip().lower()
    result = await db.execute(select(User).where(User.email == normalized))
    return result.scalar_one_or_none()


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def create_user(
    db: AsyncSession,
    full_name: str,
    email: str,
    password_hash: str,
    organisation: uuid.UUID,
    role: str = "learner",
    commit: bool = True,
) -> User:
    user = User(
        full_name=full_name.strip(),
        email=email.strip().lower(),
        password_hash=password_hash,
        organisation=organisation,
        role=role,
        is_active=True,
    )
    db.add(user)
    if commit:
        await db.commit()
        await db.refresh(user)
    else:
        await db.flush()
    return user


async def update_last_login(db: AsyncSession, user: User) -> User:
    user.last_login_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(user)
    return user


async def count_active_admins(db: AsyncSession) -> int:
    result = await db.execute(
        select(func.count(User.id)).where(
            User.role.in_(("super_admin", "admin")),
            User.is_active.is_(True),
        )
    )
    return int(result.scalar_one())


async def count_active_super_admins(db: AsyncSession) -> int:
    result = await db.execute(
        select(func.count(User.id)).where(
            User.role == "super_admin",
            User.is_active.is_(True),
        )
    )
    return int(result.scalar_one())


async def set_user_role(db: AsyncSession, user: User, new_role: str) -> User:
    user.role = new_role
    await db.commit()
    await db.refresh(user)
    return user


async def deactivate_user_record(db: AsyncSession, user: User, commit: bool = True) -> User:
    user.is_active = False
    if commit:
        await db.commit()
        await db.refresh(user)
    else:
        await db.flush()
    return user


async def list_users_paginated(
    db: AsyncSession,
    page: int,
    page_size: int,
    organisation_id: uuid.UUID | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
) -> tuple[list[tuple[User, str | None]], int]:
    """Return paginated (User, organisation_name) tuples filtered securely server-side."""
    filters = []
    if organisation_id is not None:
        filters.append(User.organisation == organisation_id)
    if role is not None:
        filters.append(User.role == role)
    if is_active is not None:
        filters.append(User.is_active.is_(is_active))
    if search:
        pattern = f"%{search.strip().lower()}%"
        filters.append(
            or_(
                func.lower(User.email).like(pattern),
                func.lower(User.full_name).like(pattern),
            )
        )

    count_stmt = select(func.count(User.id))
    data_stmt = select(User, Organization.name).outerjoin(
        Organization, Organization.id == User.organisation
    )
    if filters:
        count_stmt = count_stmt.where(*filters)
        data_stmt = data_stmt.where(*filters)

    total = int((await db.execute(count_stmt)).scalar_one())
    offset = (page - 1) * page_size
    rows = (
        await db.execute(
            data_stmt.order_by(User.created_at.desc(), User.id.asc())
            .offset(offset)
            .limit(page_size)
        )
    ).all()
    return [(row[0], row[1]) for row in rows], total
