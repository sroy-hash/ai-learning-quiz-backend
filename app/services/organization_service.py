import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import conflict, not_found
from app.models.organization import Organization
from app.repositories.organization_repository import (
    create_organization_record,
    get_organization_by_id,
    get_organization_by_slug,
    list_organizations_paginated,
)
from app.schemas.common import Page
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
)


async def create_organization(
    db: AsyncSession,
    data: OrganizationCreate,
) -> Organization:
    existing = await get_organization_by_slug(db, data.slug)
    if existing is not None:
        raise conflict(f"An organization with slug '{data.slug}' already exists.")

    try:
        return await create_organization_record(
            db=db,
            name=data.name,
            slug=data.slug,
            plan=data.plan,
        )
    except IntegrityError as error:
        await db.rollback()
        raise conflict(f"An organization with slug '{data.slug}' already exists.") from error


async def list_organizations(
    db: AsyncSession,
    page: int,
    page_size: int,
) -> Page[OrganizationResponse]:
    rows, total = await list_organizations_paginated(db, page, page_size)
    return Page(
        items=[OrganizationResponse.model_validate(org) for org in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


async def get_organization(
    db: AsyncSession,
    organization_id: uuid.UUID,
) -> Organization:
    org = await get_organization_by_id(db, organization_id)
    if org is None:
        raise not_found("Organization not found.")
    return org


async def update_organization(
    db: AsyncSession,
    organization_id: uuid.UUID,
    data: OrganizationUpdate,
) -> Organization:
    org = await get_organization_by_id(db, organization_id)
    if org is None:
        raise not_found("Organization not found.")

    updates = data.model_dump(exclude_unset=True)

    if "slug" in updates and updates["slug"] is not None and updates["slug"] != org.slug:
        conflict_org = await get_organization_by_slug(db, updates["slug"])
        if conflict_org is not None and conflict_org.id != org.id:
            raise conflict(f"An organization with slug '{updates['slug']}' already exists.")
        org.slug = updates["slug"]

    if "name" in updates and updates["name"] is not None:
        org.name = updates["name"]

    if "plan" in updates and updates["plan"] is not None:
        org.plan = updates["plan"]

    try:
        await db.commit()
        await db.refresh(org)
    except IntegrityError as error:
        await db.rollback()
        raise conflict("Organization slug already exists or violates a database constraint.") from error

    return org


async def delete_organization(
    db: AsyncSession,
    organization_id: uuid.UUID,
) -> None:
    org = await get_organization_by_id(db, organization_id)
    if org is None:
        raise not_found("Organization not found.")

    try:
        await db.delete(org)
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        raise conflict(
            "Organization cannot be deleted because it is referenced by other records."
        ) from error
