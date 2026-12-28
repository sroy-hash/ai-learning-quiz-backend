"""Current-user dependency and role guard aligned with ``01_schema.sql`` v2."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.errors import Forbidden, Unauthorized
from app.core.security import decode_access_token
from app.core.usage_context import usage_user_id
from app.models.accounts import User

ROLES = {"super_admin", "admin", "trainer", "learner"}
ADMIN_ROLES = {"super_admin", "admin"}
_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    user_id: UUID
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role in ADMIN_ROLES

    @property
    def is_staff(self) -> bool:
        return self.role in {"super_admin", "admin", "trainer"}


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncSession = Depends(get_session),
) -> CurrentUser:
    if credentials is None:
        raise Unauthorized("Missing bearer token")
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        raise Unauthorized("Invalid or expired token") from exc
    try:
        user = CurrentUser(user_id=UUID(payload["sub"]), role=str(payload["role"]))
    except (KeyError, ValueError) as exc:
        raise Unauthorized("Malformed token") from exc
    if user.role not in ROLES:
        raise Unauthorized("Malformed token")
    # The JWT alone cannot revoke access, so re-check the account on every request:
    # a deactivated or re-roled user must lose the old access immediately, not when the token expires.
    if not await account_is_active(db, user.user_id, user.role):
        raise Unauthorized("Account is inactive or its role changed; sign in again")
    usage_user_id.set(user.user_id)
    return user


async def account_is_active(db: AsyncSession, user_id: UUID, role: str) -> bool:
    result = await db.execute(select(User.is_active).where(User.id == user_id, User.role == role))
    return result.scalar_one_or_none() is True


def require_role(*roles: str) -> Callable[..., Awaitable[CurrentUser]]:
    """Router-level guard. Hierarchy: super_admin >= admin >= trainer."""
    unknown = set(roles) - ROLES
    if unknown:
        raise ValueError(f"Unknown roles: {sorted(unknown)}")
    allowed = set(roles)
    if "admin" in allowed:
        allowed.add("super_admin")
    if "trainer" in allowed:
        allowed.update(ADMIN_ROLES)

    async def dependency(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in allowed:
            raise Forbidden("Role is not allowed to do this")
        return user

    return dependency
