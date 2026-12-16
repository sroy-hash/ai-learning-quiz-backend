# from __future__ import annotations

# from datetime import datetime, timezone
# from uuid import UUID

# from sqlalchemy import select
# from sqlalchemy.ext.asyncio import AsyncSession

# # Align these imports with the actual model filenames/classes
# # in app/models before integrating.
# from app.models.account import (
#     User,
#     Organization,
#     OrganizationMembership,
#     RefreshToken,
#     Invitation,
# )


# async def get_user_by_email(
#     db: AsyncSession,
#     email: str,
# ) -> User | None:
#     """Find a user by email address."""
#     result = await db.execute(
#         select(User).where(User.email == email.lower())
#     )
#     return result.scalar_one_or_none()


# async def get_user_by_id(
#     db: AsyncSession,
#     user_id: UUID,
# ) -> User | None:
#     """Find a user by primary key."""
#     result = await db.execute(
#         select(User).where(User.id == user_id)
#     )
#     return result.scalar_one_or_none()


# async def get_organization_by_id(
#     db: AsyncSession,
#     organization_id: UUID,
# ) -> Organization | None:
#     """Find an organisation by primary key."""
#     result = await db.execute(
#         select(Organization).where(
#             Organization.id == organization_id
#         )
#     )
#     return result.scalar_one_or_none()


# async def get_user_memberships(
#     db: AsyncSession,
#     user_id: UUID,
# ) -> list[OrganizationMembership]:
#     """Return all organisation memberships for a user."""
#     result = await db.execute(
#         select(OrganizationMembership).where(
#             OrganizationMembership.user_id == user_id
#         )
#     )
#     return list(result.scalars().all())


# async def create_user(
#     db: AsyncSession,
#     **user_data,
# ) -> User:
#     """Create a user. Password hashing belongs in the service layer."""
#     user = User(**user_data)
#     db.add(user)
#     await db.flush()
#     await db.refresh(user)
#     return user


# async def create_organization(
#     db: AsyncSession,
#     **organization_data,
# ) -> Organization:
#     """Create an organisation."""
#     organization = Organization(**organization_data)
#     db.add(organization)
#     await db.flush()
#     await db.refresh(organization)
#     return organization


# async def create_membership(
#     db: AsyncSession,
#     **membership_data,
# ) -> OrganizationMembership:
#     """Create a user-to-organisation membership."""
#     membership = OrganizationMembership(**membership_data)
#     db.add(membership)
#     await db.flush()
#     await db.refresh(membership)
#     return membership


# async def get_refresh_token(
#     db: AsyncSession,
#     token_hash: str,
# ) -> RefreshToken | None:
#     """Find a refresh token using its stored hash."""
#     result = await db.execute(
#         select(RefreshToken).where(
#             RefreshToken.token_hash == token_hash
#         )
#     )
#     return result.scalar_one_or_none()


# async def create_refresh_token(
#     db: AsyncSession,
#     **token_data,
# ) -> RefreshToken:
#     """Persist a hashed refresh token."""
#     token = RefreshToken(**token_data)
#     db.add(token)
#     await db.flush()
#     await db.refresh(token)
#     return token


# async def revoke_refresh_token(
#     db: AsyncSession,
#     token: RefreshToken,
# ) -> None:
#     """Revoke a refresh token."""
#     token.revoked_at = datetime.now(timezone.utc)
#     await db.flush()


# async def get_invitation_by_token_hash(
#     db: AsyncSession,
#     token_hash: str,
# ) -> Invitation | None:
#     """Find an invitation using its stored token hash."""
#     result = await db.execute(
#         select(Invitation).where(
#             Invitation.token_hash == token_hash
#         )
#     )
#     return result.scalar_one_or_none()


"""Authentication: database queries. Owner: B1.

Every query on a tenant table takes org_id as a required argument. The lookups by user, email, token hash and
invitation hash below are the pre-authentication exceptions: no organisation is known yet, and the organisation
comes from the row that is found.
"""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.accounts import Invitation, Membership, Organization, RefreshToken, User


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email.lower()))
    return result.scalar_one_or_none()


async def get_user_by_id(db: AsyncSession, user_id: UUID) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_organization_by_id(db: AsyncSession, org_id: UUID) -> Organization | None:
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    return result.scalar_one_or_none()


async def get_user_memberships(db: AsyncSession, user_id: UUID) -> list[Membership]:
    result = await db.execute(select(Membership).where(Membership.user_id == user_id))
    return list(result.scalars().all())


async def get_membership(db: AsyncSession, org_id: UUID, user_id: UUID) -> Membership | None:
    result = await db.execute(select(Membership).where(Membership.org_id == org_id, Membership.user_id == user_id))
    return result.scalar_one_or_none()


async def create_user(db: AsyncSession, *, email: str, password_hash: str, full_name: str) -> User:
    """Password hashing belongs in the service layer. The email is lower-cased here to satisfy email_lowercase."""
    user = User(email=email.lower(), password_hash=password_hash, full_name=full_name)
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


async def create_organization(db: AsyncSession, *, name: str, slug: str) -> Organization:
    organization = Organization(name=name, slug=slug)
    db.add(organization)
    await db.flush()
    await db.refresh(organization)
    return organization


async def create_membership(db: AsyncSession, *, org_id: UUID, user_id: UUID, role: str) -> Membership:
    membership = Membership(org_id=org_id, user_id=user_id, role=role)
    db.add(membership)
    await db.flush()
    await db.refresh(membership)
    return membership


async def get_refresh_token(db: AsyncSession, token_hash: str) -> RefreshToken | None:
    result = await db.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    return result.scalar_one_or_none()


async def create_refresh_token(
    db: AsyncSession, *, user_id: UUID, org_id: UUID, token_hash: str, expires_at: datetime
) -> RefreshToken:
    """Persist a hashed refresh token. org_id lets a refresh restore the organisation (open issue 3)."""
    token = RefreshToken(user_id=user_id, org_id=org_id, token_hash=token_hash, expires_at=expires_at)
    db.add(token)
    await db.flush()
    await db.refresh(token)
    return token


async def revoke_refresh_token(db: AsyncSession, token: RefreshToken) -> None:
    token.revoked_at = datetime.now(UTC)
    await db.flush()


async def get_invitation_by_token_hash(db: AsyncSession, token_hash: str) -> Invitation | None:
    result = await db.execute(select(Invitation).where(Invitation.token_hash == token_hash))
    return result.scalar_one_or_none()


async def mark_invitation_accepted(db: AsyncSession, invitation: Invitation) -> None:
    invitation.accepted_at = datetime.now(UTC)
    await db.flush()
