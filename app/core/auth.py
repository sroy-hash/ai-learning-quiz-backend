import uuid
from dataclasses import dataclass

import jwt
from fastapi import Depends, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import forbidden, unauthorized
from app.db.dependencies import get_db
from app.models.reference import User


# Matches the live public.users role check constraint
ADMIN_ROLES = ("super_admin", "admin")
STAFF_ROLES = ("super_admin", "admin", "trainer")
ALL_ROLES = ("super_admin", "admin", "trainer", "learner")

# Registers BearerAuth in OpenAPI/Swagger UI so the "Authorize" button appears.
# auto_error=False lets us return our standard 401 JSON error shape on missing tokens.
bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="BearerAuth",
    bearerFormat="JWT",
    description="Paste a signed JWT access token (without the 'Bearer ' prefix).",
)


@dataclass
class CurrentUser:
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    organisation: uuid.UUID | None = None
    is_active: bool = True

    @property
    def is_super_admin(self) -> bool:
        return self.role == "super_admin"

    @property
    def is_admin(self) -> bool:
        return self.role in ADMIN_ROLES

    @property
    def is_staff(self) -> bool:
        # Admins and super_admins can do everything a trainer can
        return self.role in STAFF_ROLES

    @property
    def is_learner(self) -> bool:
        return self.role == "learner"


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> CurrentUser:
    """Validate Bearer JWT token and load the active user from PostgreSQL."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials.strip():
        raise unauthorized("Missing or invalid Authorization Bearer token.")

    token = credentials.credentials.strip()

    if not settings.JWT_SECRET_KEY:
        raise unauthorized("JWT authentication is not configured on the server.")

    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.ExpiredSignatureError as error:
        raise unauthorized("Access token has expired.") from error
    except jwt.InvalidTokenError as error:
        raise unauthorized("Invalid access token.") from error

    token_type = payload.get("type")
    if token_type is not None and token_type != "access":
        raise unauthorized("Invalid token type. Access token required.")

    raw_user_id = payload.get("user_id") or payload.get("sub")
    if not raw_user_id:
        raise unauthorized("Access token is missing user identifier.")

    try:
        user_id = uuid.UUID(str(raw_user_id))
    except ValueError as error:
        raise unauthorized("Access token has an invalid user identifier.") from error

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise unauthorized("User account is not found or inactive.")

    return CurrentUser(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        organisation=user.organisation,
        is_active=user.is_active,
    )


def require_roles(*allowed_roles: str):
    """Build a FastAPI dependency that restricts an endpoint to specific roles."""

    async def _check_role(
        current_user: CurrentUser = Depends(get_current_user),
    ) -> CurrentUser:
        # super_admin inherits admin permissions, admin inherits trainer permissions
        if current_user.role in allowed_roles:
            return current_user
        if current_user.role == "super_admin" and "admin" in allowed_roles:
            return current_user
        if current_user.role in ADMIN_ROLES and "trainer" in allowed_roles:
            return current_user
        raise forbidden("Your role is not allowed to access this resource.")

    return _check_role
