"""Authentication: business rules aligned to ``01_schema.sql`` v2 (single organisation: Nisum)."""

import time
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    account_fingerprint,
    create_access_token,
    create_password_reset_token,
    decode_password_reset_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.repositories import auth as auth_repository

RESET_EMAIL_COOLDOWN = 300.0  # seconds; stops anyone flooding a user's mailbox (per process)
_reset_emailed_at: dict[UUID, float] = {}


class AuthService:
    """Authentication workflows and transaction management (single organisation)."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    @staticmethod
    def _auth_response(user, raw_refresh_token: str) -> dict:
        return {
            "access_token": create_access_token(user.id, user.role),
            "refresh_token": raw_refresh_token,
            "token_type": "bearer",
            "expires_in": settings.access_token_minutes * 60,
            "user": {
                "id": user.id,
                "name": user.full_name,
                "email": user.email,
                "role": user.role,
            },
            "role": user.role,
        }

    async def _issue_tokens(
        self,
        user,
        *,
        family_id: UUID | None = None,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> tuple[dict, UUID]:
        raw_refresh_token = generate_opaque_token()
        token_row = await auth_repository.create_refresh_token(
            self.db,
            user_id=user.id,
            family_id=family_id or uuid4(),
            token_hash=hash_token(raw_refresh_token),
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_days),
            user_agent=user_agent,
            ip_address=ip_address,
        )
        return self._auth_response(user, raw_refresh_token), token_row.id

    async def login(
        self,
        request,
        *,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> dict:
        """Authenticate a user and issue access + refresh tokens."""
        user = await auth_repository.get_user_by_email(self.db, request.email)
        if user is None or not verify_password(user.password_hash, request.password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account is inactive.",
            )
        try:
            user.last_login_at = datetime.now(UTC)
            response, _ = await self._issue_tokens(
                user, user_agent=user_agent, ip_address=ip_address
            )
            await self.db.commit()
            return response
        except Exception:
            await self.db.rollback()
            raise

    async def refresh(
        self,
        raw_refresh_token: str,
        *,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> dict:
        """Validate and rotate a refresh token within its family."""
        try:
            stored_token = await auth_repository.get_refresh_token(
                self.db, hash_token(raw_refresh_token)
            )
            now = datetime.now(UTC)
            if stored_token is not None and stored_token.revoked_at is not None:
                # A used token came back, so it was probably stolen: end the whole sign-in, on both sides.
                await auth_repository.revoke_family(self.db, stored_token.family_id)
                await self.db.commit()
            if (
                stored_token is None
                or stored_token.revoked_at is not None
                or stored_token.expires_at <= now
            ):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or expired refresh token.",
                )

            user = await auth_repository.get_user_by_id(self.db, stored_token.user_id)
            if user is None or not user.is_active:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="User is unavailable.",
                )

            response, new_token_id = await self._issue_tokens(
                user,
                family_id=stored_token.family_id,
                user_agent=user_agent,
                ip_address=ip_address,
            )
            await auth_repository.revoke_refresh_token(
                self.db, stored_token, replaced_by=new_token_id
            )
            await self.db.commit()
            return response
        except Exception:
            await self.db.rollback()
            raise

    async def logout(self, raw_refresh_token: str) -> None:
        """Revoke the supplied refresh token."""
        try:
            stored_token = await auth_repository.get_refresh_token(
                self.db, hash_token(raw_refresh_token)
            )
            if stored_token is not None and stored_token.revoked_at is None:
                await auth_repository.revoke_refresh_token(self.db, stored_token)
            await self.db.commit()
        except Exception:
            await self.db.rollback()
            raise

    async def accept_invite(
        self,
        request,
        *,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> dict:
        """Accept an open invitation and create the invited user account."""
        try:
            invitation = await auth_repository.get_invitation_by_token_hash(
                self.db, hash_token(request.token)
            )
            now = datetime.now(UTC)
            if (
                invitation is None
                or invitation.accepted_at is not None
                or invitation.revoked_at is not None
                or invitation.expires_at <= now
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid or expired invitation.",
                )

            existing = await auth_repository.get_user_by_email(self.db, invitation.email)
            if existing is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An account with this email already exists.",
                )

            user = await auth_repository.create_user(
                self.db,
                email=invitation.email,
                password_hash=hash_password(request.password),
                full_name=request.name,
                role=invitation.role,
            )
            await auth_repository.mark_invitation_accepted(
                self.db, invitation, accepted_user_id=user.id
            )
            response, _ = await self._issue_tokens(
                user, user_agent=user_agent, ip_address=ip_address
            )
            await self.db.commit()
            return response
        except Exception:
            await self.db.rollback()
            raise

    async def get_current_user(self, user_id: UUID) -> dict:
        """Return the authenticated user's profile and role."""
        user = await auth_repository.get_user_by_id(self.db, user_id)
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found.",
            )
        return {
            "user": {
                "id": user.id,
                "name": user.full_name,
                "email": user.email,
                "role": user.role,
            },
            "role": user.role,
        }

    async def update_profile(self, user_id: UUID, name: str) -> dict:
        user = await auth_repository.get_user_by_id(self.db, user_id)
        if user is not None:
            user.full_name = name
            await self.db.commit()
        return await self.get_current_user(user_id)

    async def _set_password(self, user, password: str) -> None:
        """Also signs out every device: whoever knew the old password must not stay signed in."""
        user.password_hash = hash_password(password)
        await auth_repository.revoke_all_refresh_tokens(self.db, user.id)

    async def change_password(
        self,
        user_id: UUID,
        request,
        *,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> dict:
        """Returns new tokens, so only this device stays signed in."""
        user = await auth_repository.lock_user(self.db, user_id)
        if user is None or not verify_password(user.password_hash, request.current_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect.",
            )
        await self._set_password(user, request.new_password)
        response, _ = await self._issue_tokens(user, user_agent=user_agent, ip_address=ip_address)
        await self.db.commit()
        return response

    async def reset_email_for(self, email: str) -> dict | None:
        """What to send for a forgotten password; None for unknown, inactive or just-emailed accounts."""
        user = await auth_repository.get_user_by_email(self.db, email)
        now = time.monotonic()
        if user is None or not user.is_active:
            return None
        if now - _reset_emailed_at.get(user.id, -RESET_EMAIL_COOLDOWN) < RESET_EMAIL_COOLDOWN:
            return None
        _reset_emailed_at[user.id] = now
        token = create_password_reset_token(user.id, user.password_hash, user.role)
        return {
            "to_email": user.email,
            "reset_url": f"{settings.frontend_url.rstrip('/')}/reset-password/{token}",
            "valid_hours": settings.password_reset_hours,
        }

    async def reset_password(self, token: str, password: str) -> None:
        """Set a new password with a one-time link (emailed, or handed out by an admin)."""
        invalid = HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset link.",
        )
        try:
            user_id, fingerprint = decode_password_reset_token(token)
        except (jwt.PyJWTError, ValueError) as error:
            raise invalid from error
        user = await auth_repository.lock_user(self.db, user_id)
        if user is None or not user.is_active or account_fingerprint(user.password_hash, user.role) != fingerprint:
            raise invalid
        await self._set_password(user, password)
        await self.db.commit()
