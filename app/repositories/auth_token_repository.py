import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth_tokens import RefreshToken


async def create_refresh_token(
    db: AsyncSession,
    user_id: uuid.UUID,
    family_id: uuid.UUID,
    token_hash: str,
    expires_at: datetime,
    user_agent: str | None = None,
    ip_address: str | None = None,
    commit: bool = True,
) -> RefreshToken:
    token = RefreshToken(
        user_id=user_id,
        family_id=family_id,
        token_hash=token_hash,
        expires_at=expires_at,
        user_agent=user_agent[:500] if user_agent else None,
        ip_address=ip_address,
    )
    db.add(token)
    if commit:
        await db.commit()
        await db.refresh(token)
    else:
        await db.flush()
    return token


async def get_refresh_token_by_hash(
    db: AsyncSession,
    token_hash: str,
    for_update: bool = False,
) -> RefreshToken | None:
    stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    if for_update:
        stmt = stmt.with_for_update()
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def revoke_refresh_token(
    db: AsyncSession,
    token: RefreshToken,
    revoked_at: datetime,
    replaced_by: uuid.UUID | None = None,
    commit: bool = True,
) -> RefreshToken:
    token.revoked_at = revoked_at
    if replaced_by is not None:
        token.replaced_by = replaced_by
    if commit:
        await db.commit()
        await db.refresh(token)
    else:
        await db.flush()
    return token


async def revoke_token_family(
    db: AsyncSession,
    family_id: uuid.UUID,
    revoked_at: datetime,
    commit: bool = True,
) -> None:
    await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.family_id == family_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=revoked_at)
    )
    if commit:
        await db.commit()


async def revoke_all_user_refresh_tokens(
    db: AsyncSession,
    user_id: uuid.UUID,
    revoked_at: datetime,
    commit: bool = True,
) -> None:
    await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=revoked_at)
    )
    if commit:
        await db.commit()
