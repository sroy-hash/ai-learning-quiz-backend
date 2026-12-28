"""Authentication: database queries aligned to ``01_schema.sql`` v2 (single organisation)."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.accounts import Invitation, RefreshToken, User


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email.lower().strip()))
    return result.scalar_one_or_none()


async def get_user_by_id(db: AsyncSession, user_id: UUID) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def create_user(
    db: AsyncSession,
    *,
    email: str,
    password_hash: str,
    full_name: str,
    role: str = "learner",
) -> User:
    """Create a user, transparently populating ``users.organisation`` when present.

    Live Supabase includes ``public.users.organisation NOT NULL`` referencing
    ``public.organizations(id)`` (Nisum), while the baseline 25-table test
    schema does not. Both schemas are supported cleanly without hardcoding IDs.
    """
    clean_email = email.lower().strip()
    clean_name = full_name.strip()

    has_org_col = (
        await db.execute(
            text(
                """
                SELECT 1
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = 'users'
                  AND column_name = 'organisation'
                """
            )
        )
    ).scalar_one_or_none()

    if has_org_col:
        org_id = (
            await db.execute(
                text(
                    """
                    SELECT id
                    FROM public.organizations
                    ORDER BY (lower(btrim(name)) = 'nisum') DESC, created_at ASC, id ASC
                    LIMIT 1
                    """
                )
            )
        ).scalar_one_or_none()
        if org_id is None:
            raise ValueError("Cannot create user: public.organizations has no rows.")
        new_id = (
            await db.execute(
                text(
                    """
                    INSERT INTO public.users (email, password_hash, full_name, role, organisation)
                    VALUES (:email, :password_hash, :full_name, :role, :organisation)
                    RETURNING id
                    """
                ),
                {
                    "email": clean_email,
                    "password_hash": password_hash,
                    "full_name": clean_name,
                    "role": role,
                    "organisation": org_id,
                },
            )
        ).scalar_one()
        user = await get_user_by_id(db, new_id)
        assert user is not None
        return user

    user = User(
        email=clean_email,
        password_hash=password_hash,
        full_name=clean_name,
        role=role,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


async def get_refresh_token(db: AsyncSession, token_hash: str) -> RefreshToken | None:
    result = await db.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update())
    return result.scalar_one_or_none()


async def create_refresh_token(
    db: AsyncSession,
    *,
    user_id: UUID,
    family_id: UUID,
    token_hash: str,
    expires_at: datetime,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> RefreshToken:
    token = RefreshToken(
        user_id=user_id,
        family_id=family_id,
        token_hash=token_hash,
        expires_at=expires_at,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    db.add(token)
    await db.flush()
    await db.refresh(token)
    return token


async def revoke_refresh_token(
    db: AsyncSession,
    token: RefreshToken,
    *,
    replaced_by: UUID | None = None,
) -> None:
    token.revoked_at = datetime.now(UTC)
    if replaced_by is not None:
        token.replaced_by = replaced_by
    await db.flush()


async def revoke_family(db: AsyncSession, family_id: UUID) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


async def get_invitation_by_token_hash(db: AsyncSession, token_hash: str) -> Invitation | None:
    result = await db.execute(select(Invitation).where(Invitation.token_hash == token_hash))
    return result.scalar_one_or_none()


async def mark_invitation_accepted(
    db: AsyncSession,
    invitation: Invitation,
    *,
    accepted_user_id: UUID,
) -> None:
    invitation.accepted_at = datetime.now(UTC)
    invitation.accepted_user_id = accepted_user_id
    await db.flush()


async def lock_user(db: AsyncSession, user_id: UUID) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id).with_for_update())
    return result.scalar_one_or_none()


async def revoke_all_refresh_tokens(db: AsyncSession, user_id: UUID) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
