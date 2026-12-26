import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization


async def create_organization_record(
    db: AsyncSession,
    name: str,
    slug: str,
    plan: str,
) -> Organization:
    org = Organization(name=name, slug=slug, plan=plan)
    db.add(org)
    await db.commit()
    await db.refresh(org)
    return org


async def list_organizations_paginated(
    db: AsyncSession,
    page: int,
    page_size: int,
) -> tuple[list[Organization], int]:
    total = (await db.execute(select(func.count(Organization.id)))).scalar_one()
    offset = (page - 1) * page_size
    result = await db.execute(
        select(Organization)
        .order_by(Organization.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    return list(result.scalars().all()), int(total)


async def get_organization_by_id(
    db: AsyncSession,
    organization_id: uuid.UUID,
) -> Organization | None:
    result = await db.execute(
        select(Organization).where(Organization.id == organization_id)
    )
    return result.scalar_one_or_none()


async def get_organization_by_slug(
    db: AsyncSession,
    slug: str,
) -> Organization | None:
    result = await db.execute(select(Organization).where(Organization.slug == slug))
    return result.scalar_one_or_none()


async def get_organization_by_name(
    db: AsyncSession,
    name: str,
) -> Organization | None:
    """Return the first organization matching name (case-insensitive, oldest first)."""
    normalized = name.strip().lower()
    result = await db.execute(
        select(Organization)
        .where(func.lower(func.btrim(Organization.name)) == normalized)
        .order_by(Organization.created_at.asc(), Organization.id.asc())
        .limit(1)
    )
    return result.scalar_one_or_none()
