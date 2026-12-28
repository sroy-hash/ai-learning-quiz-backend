"""Password hashing (Argon2), opaque-token hashing, and JWT access tokens (single-org v2)."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import settings

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def generate_opaque_token() -> str:
    """Refresh and invitation tokens: random string handed to the client, only its hash is stored."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_access_token(user_id: UUID, role: str) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Raises jwt.PyJWTError when the token is expired or invalid."""
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["exp", "sub", "role"]},
    )


def account_fingerprint(password_hash: str, role: str) -> str:
    return hash_token(f"{role}:{password_hash}")


def create_password_reset_token(user_id: UUID, password_hash: str, role: str) -> str:
    """Signed, so nothing is stored. Bound to the current password and role: using it once, or promoting
    the account afterwards, makes it invalid.
    """
    payload = {
        "sub": str(user_id),
        "purpose": "password_reset",
        "pwd": account_fingerprint(password_hash, role),
        "exp": datetime.now(UTC) + timedelta(hours=settings.password_reset_hours),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_password_reset_token(token: str) -> tuple[UUID, str]:
    """Returns the user id and the account fingerprint. Raises jwt.PyJWTError when invalid."""
    claims = jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["exp", "sub", "pwd", "purpose"]},
    )
    if claims["purpose"] != "password_reset":
        raise jwt.InvalidTokenError("Not a password reset token")
    return UUID(claims["sub"]), claims["pwd"]
