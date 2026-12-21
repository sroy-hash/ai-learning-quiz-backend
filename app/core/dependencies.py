"""Current-user dependency and role guard. org_id always comes from the token, never from the request."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import Forbidden, Unauthorized
from app.core.security import decode_access_token


from fastapi import Depends


ROLES = {"admin", "trainer", "learner"}
_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    user_id: UUID
    org_id: UUID
    role: str


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> CurrentUser:
    if credentials is None:
        raise Unauthorized("Missing bearer token")
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        raise Unauthorized("Invalid or expired token") from exc
    try:
        user = CurrentUser(UUID(payload["sub"]), UUID(payload["org_id"]), str(payload["role"]))
    except (KeyError, ValueError) as exc:
        raise Unauthorized("Malformed token") from exc
    if user.role not in ROLES:
        raise Unauthorized("Malformed token")
    return user


def require_role(*roles: str) -> Callable[..., Awaitable[CurrentUser]]:
    """Router-level guard. An Admin can do everything a Trainer can."""
    unknown = set(roles) - ROLES
    if unknown:
        raise ValueError(f"Unknown roles: {sorted(unknown)}")
    allowed = set(roles) | ({"admin"} if "trainer" in roles else set())

    async def dependency(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in allowed:
            raise Forbidden("Role is not allowed to do this")
        return user

    return dependency
