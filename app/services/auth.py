# from __future__ import annotations

# from datetime import datetime, timezone
# from typing import Any
# from uuid import UUID

# from fastapi import HTTPException, status
# from sqlalchemy.ext.asyncio import AsyncSession

# from app.repositories import auth as auth_repository


# class AuthService:
#     """Authentication workflows and transaction management."""

#     def __init__(
#         self,
#         db: AsyncSession,
#         security: Any,
#     ) -> None:
#         self.db = db
#         self.security = security

#     async def signup(self, request: Any) -> dict:
#         """Create an organisation and its first Admin user."""

#         existing_user = await auth_repository.get_user_by_email(
#             self.db, request.email
#         )
#         if existing_user:
#             raise HTTPException(
#                 status_code=status.HTTP_409_CONFLICT,
#                 detail="An account with this email already exists.",
#             )

#         try:
#             organization = await auth_repository.create_organization(
#                 self.db,
#                 name=request.organization_name,
#             )

#             password_hash = self.security.hash_password(
#                 request.password
#             )

#             user = await auth_repository.create_user(
#                 self.db,
#                 name=request.name,
#                 email=request.email.lower(),
#                 password_hash=password_hash,
#             )

#             membership = await auth_repository.create_membership(
#                 self.db,
#                 user_id=user.id,
#                 organization_id=organization.id,
#                 role="Admin",
#             )

#             result = await self._issue_tokens(
#                 user, organization, membership.role
#             )

#             await self.db.commit()
#             return result

#         except Exception:
#             await self.db.rollback()
#             raise

#     async def login(self, request: Any) -> dict:
#         """Authenticate a user and resolve their organisation."""

#         user = await auth_repository.get_user_by_email(
#             self.db, request.email
#         )

#         if not user or not self.security.verify_password(
#             request.password, user.password_hash
#         ):
#             raise HTTPException(
#                 status_code=status.HTTP_401_UNAUTHORIZED,
#                 detail="Invalid email or password.",
#             )

#         memberships = await auth_repository.get_user_memberships(
#             self.db, user.id
#         )

#         if not memberships:
#             raise HTTPException(
#                 status_code=status.HTTP_403_FORBIDDEN,
#                 detail="No organisation membership found.",
#             )

#         if request.org_id:
#             membership = next(
#                 (
#                     item for item in memberships
#                     if item.organization_id == request.org_id
#                 ),
#                 None,
#             )
#             if not membership:
#                 raise HTTPException(
#                     status_code=status.HTTP_403_FORBIDDEN,
#                     detail="You are not a member of this organisation.",
#                 )

#         elif len(memberships) > 1:
#             return {
#                 "requires_organization_selection": True,
#                 "organizations": [
#                     {
#                         "id": str(item.organization_id),
#                         "role": item.role,
#                     }
#                     for item in memberships
#                 ],
#             }
#         else:
#             membership = memberships[0]

#         organization = await auth_repository.get_organization_by_id(
#             self.db, membership.organization_id
#         )

#         if organization is None:
#             raise HTTPException(
#                 status_code=status.HTTP_404_NOT_FOUND,
#                 detail="Organisation not found.",
#             )

#         result = await self._issue_tokens(
#             user, organization, membership.role
#         )
#         await self.db.commit()
#         return result

#     async def refresh(self, raw_refresh_token: str) -> dict:
#         """Rotate a refresh token after validating its stored hash."""

#         token_hash = self.security.hash_refresh_token(
#             raw_refresh_token
#         )

#         stored_token = await auth_repository.get_refresh_token(
#             self.db, token_hash
#         )

#         now = datetime.now(timezone.utc)

#         if (
#             stored_token is None
#             or stored_token.revoked_at is not None
#             or stored_token.expires_at <= now
#         ):
#             raise HTTPException(
#                 status_code=status.HTTP_401_UNAUTHORIZED,
#                 detail="Invalid or expired refresh token.",
#             )

#         try:
#             user = await auth_repository.get_user_by_id(
#                 self.db, stored_token.user_id
#             )
#             if user is None:
#                 raise HTTPException(
#                     status_code=status.HTTP_401_UNAUTHORIZED,
#                     detail="User no longer exists.",
#                 )

#             memberships = await auth_repository.get_user_memberships(
#                 self.db, user.id
#             )
#             membership = next(
#                 (
#                     item for item in memberships
#                     if item.organization_id
#                     == stored_token.organization_id
#                 ),
#                 None,
#             )

#             if membership is None:
#                 raise HTTPException(
#                     status_code=status.HTTP_403_FORBIDDEN,
#                     detail="Organisation membership is no longer active.",
#                 )

#             organization = await auth_repository.get_organization_by_id(
#                 self.db, membership.organization_id
#             )
#             if organization is None:
#                 raise HTTPException(
#                     status_code=status.HTTP_401_UNAUTHORIZED,
#                     detail="Organisation no longer exists.",
#                 )

#             await auth_repository.revoke_refresh_token(
#                 self.db, stored_token
#             )

#             result = await self._issue_tokens(
#                 user, organization, membership.role
#             )

#             await self.db.commit()
#             return result

#         except Exception:
#             await self.db.rollback()
#             raise

#     async def logout(self, raw_refresh_token: str) -> None:
#         """Revoke the supplied refresh token."""

#         token_hash = self.security.hash_refresh_token(
#             raw_refresh_token
#         )

#         stored_token = await auth_repository.get_refresh_token(
#             self.db, token_hash
#         )

#         if stored_token is not None and stored_token.revoked_at is None:
#             await auth_repository.revoke_refresh_token(
#                 self.db, stored_token
#             )
#             await self.db.commit()

#     async def get_current_user(
#         self,
#         user_id: UUID,
#         organization_id: UUID,
#     ) -> dict:
#         """Return the authenticated user's organisation context."""

#         user = await auth_repository.get_user_by_id(
#             self.db, user_id
#         )
#         if user is None:
#             raise HTTPException(
#                 status_code=status.HTTP_404_NOT_FOUND,
#                 detail="User not found.",
#             )

#         memberships = await auth_repository.get_user_memberships(
#             self.db, user.id
#         )
#         membership = next(
#             (
#                 item for item in memberships
#                 if item.organization_id == organization_id
#             ),
#             None,
#         )

#         if membership is None:
#             raise HTTPException(
#                 status_code=status.HTTP_403_FORBIDDEN,
#                 detail="You do not belong to this organisation.",
#             )

#         organization = await auth_repository.get_organization_by_id(
#             self.db, organization_id
#         )
#         if organization is None:
#             raise HTTPException(
#                 status_code=status.HTTP_404_NOT_FOUND,
#                 detail="Organisation not found.",
#             )

#         return {
#             "user": user,
#             "organization": organization,
#             "role": membership.role,
#         }

#     async def _issue_tokens(
#         self,
#         user: Any,
#         organization: Any,
#         role: str,
#     ) -> dict:
#         """Generate access and refresh tokens and persist the refresh hash."""

#         access_token = self.security.create_access_token(
#             user_id=str(user.id),
#             organization_id=str(organization.id),
#             role=role,
#         )

#         raw_refresh_token = self.security.create_refresh_token(
#             user_id=str(user.id),
#             organization_id=str(organization.id),
#         )

#         refresh_hash = self.security.hash_refresh_token(
#             raw_refresh_token
#         )

#         expires_at = self.security.refresh_token_expiry()

#         await auth_repository.create_refresh_token(
#             self.db,
#             user_id=user.id,
#             organization_id=organization.id,
#             token_hash=refresh_hash,
#             expires_at=expires_at,
#         )

#         return {
#             "access_token": access_token,
#             "refresh_token": raw_refresh_token,
#             "token_type": "bearer",
#             "expires_in": 1800,
#             "user": user,
#             "organization": organization,
#             "role": role,
#         }


"""Authentication: business rules and ownership checks. Owner: B1."""

import re
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.repositories import auth as auth_repository


class AuthService:
    """Authentication workflows and transaction management."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    @staticmethod
    def _organization_slug(name: str) -> str:
        base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        return f"{base or 'organization'}-{uuid4().hex[:8]}"

    @staticmethod
    def _auth_response(user, organization, role: str, raw_refresh_token: str) -> dict:
        return {
            "access_token": create_access_token(user.id, organization.id, role),
            "refresh_token": raw_refresh_token,
            "token_type": "bearer",
            "expires_in": settings.access_token_minutes * 60,
            "user": {
                "id": user.id,
                "name": user.full_name,
                "email": user.email,
            },
            "organization": {
                "id": organization.id,
                "name": organization.name,
            },
            "role": role,
        }

    async def _issue_tokens(self, user, organization, role: str) -> dict:
        raw_refresh_token = generate_opaque_token()

        await auth_repository.create_refresh_token(
            self.db,
            user_id=user.id,
            org_id=organization.id,
            token_hash=hash_token(raw_refresh_token),
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_days),
        )

        return self._auth_response(user, organization, role, raw_refresh_token)

    async def signup(self, request) -> dict:
        """Create an organisation and its first Admin user atomically."""

        try:
            existing_user = await auth_repository.get_user_by_email(self.db, request.email)
            if existing_user:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An account with this email already exists.",
                )

            organization = await auth_repository.create_organization(
                self.db,
                name=request.organization_name,
                slug=self._organization_slug(request.organization_name),
            )

            user = await auth_repository.create_user(
                self.db,
                email=request.email,
                password_hash=hash_password(request.password),
                full_name=request.name,
            )

            membership = await auth_repository.create_membership(
                self.db,
                org_id=organization.id,
                user_id=user.id,
                role="admin",
            )

            response = await self._issue_tokens(user, organization, membership.role)

            await self.db.commit()
            return response

        except Exception:
            await self.db.rollback()
            raise

    async def login(self, request) -> dict:
        """Authenticate a user and resolve their organisation."""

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

        memberships = await auth_repository.get_user_memberships(self.db, user.id)

        if not memberships:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No organisation membership found.",
            )

        if request.org_id is not None:
            membership = await auth_repository.get_membership(self.db, request.org_id, user.id)
            if membership is None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You are not a member of this organisation.",
                )

        elif len(memberships) > 1:
            organizations = []
            for item in memberships:
                organization = await auth_repository.get_organization_by_id(self.db, item.org_id)
                if organization is not None:
                    organizations.append(
                        {
                            "id": str(organization.id),
                            "name": organization.name,
                            "role": item.role,
                        }
                    )

            return {
                "requires_organization_selection": True,
                "organizations": organizations,
            }

        else:
            membership = memberships[0]

        organization = await auth_repository.get_organization_by_id(self.db, membership.org_id)
        if organization is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organisation not found.",
            )

        try:
            response = await self._issue_tokens(user, organization, membership.role)
            await self.db.commit()
            return response
        except Exception:
            await self.db.rollback()
            raise

    async def refresh(self, raw_refresh_token: str) -> dict:
        """Validate and rotate a refresh token."""

        try:
            stored_token = await auth_repository.get_refresh_token(self.db, hash_token(raw_refresh_token))

            now = datetime.now(UTC)

            if stored_token is None or stored_token.revoked_at is not None or stored_token.expires_at <= now:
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

            membership = await auth_repository.get_membership(self.db, stored_token.org_id, user.id)

            if membership is None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Organisation membership is no longer active.",
                )

            organization = await auth_repository.get_organization_by_id(self.db, stored_token.org_id)

            if organization is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Organisation no longer exists.",
                )

            await auth_repository.revoke_refresh_token(self.db, stored_token)

            response = await self._issue_tokens(user, organization, membership.role)

            await self.db.commit()
            return response

        except Exception:
            await self.db.rollback()
            raise

    async def logout(self, raw_refresh_token: str) -> None:
        """Revoke the supplied refresh token."""

        try:
            stored_token = await auth_repository.get_refresh_token(self.db, hash_token(raw_refresh_token))

            if stored_token is not None and stored_token.revoked_at is None:
                await auth_repository.revoke_refresh_token(self.db, stored_token)

            await self.db.commit()

        except Exception:
            await self.db.rollback()
            raise

    async def get_current_user(self, user_id: UUID, org_id: UUID) -> dict:
        """Return the authenticated user's organisation context."""

        user = await auth_repository.get_user_by_id(self.db, user_id)

        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found.",
            )

        membership = await auth_repository.get_membership(self.db, org_id, user.id)

        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not belong to this organisation.",
            )

        organization = await auth_repository.get_organization_by_id(self.db, org_id)

        if organization is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organisation not found.",
            )

        return {
            "user": {
                "id": user.id,
                "name": user.full_name,
                "email": user.email,
            },
            "organization": {
                "id": organization.id,
                "name": organization.name,
            },
            "role": membership.role,
        }
