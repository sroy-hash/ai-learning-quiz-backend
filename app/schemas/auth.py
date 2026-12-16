# from uuid import UUID

# from pydantic import BaseModel, ConfigDict, EmailStr, Field


# # Signup
# class SignupRequest(BaseModel):
#     organization_name: str = Field(min_length=2, max_length=150)
#     name: str = Field(min_length=2, max_length=150)
#     email: EmailStr
#     password: str = Field(min_length=10, max_length=128)


# # Login
# class LoginRequest(BaseModel):
#     email: EmailStr
#     password: str = Field(min_length=1, max_length=128)
#     org_id: UUID | None = None


# # Refresh and Logout
# class RefreshRequest(BaseModel):
#     refresh_token: str = Field(min_length=1)


# # Accept Invitation
# class AcceptInviteRequest(BaseModel):
#     token: str = Field(min_length=1)
#     name: str = Field(min_length=2, max_length=150)
#     password: str = Field(min_length=10, max_length=128)


# # User response
# class AuthUser(BaseModel):
#     id: UUID
#     name: str
#     email: EmailStr


# # Organisation response
# class AuthOrganization(BaseModel):
#     id: UUID
#     name: str


# # Authentication response
# class AuthResponse(BaseModel):
#     access_token: str
#     refresh_token: str
#     token_type: str = "bearer"
#     expires_in: int = 1800
#     user: AuthUser
#     organization: AuthOrganization
#     role: str


# # Current user response
# class MeResponse(BaseModel):
#     user: AuthUser
#     organization: AuthOrganization
#     role: str


"""Authentication: Pydantic v2 request and response models. Owner: B1.

Field lists are agreed in days 1-2 and published through the generated OpenAPI file.
"""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, EmailStr, Field

from app.core.config import settings

# The database requires users.email = lower(email); EmailStr only lower-cases the domain, so the whole address is
# lower-cased here, once, for every schema that carries an email.
Email = Annotated[EmailStr, AfterValidator(str.lower)]
Role = Literal["admin", "trainer", "learner"]


class SignupRequest(BaseModel):
    organization_name: str = Field(min_length=2, max_length=150)
    name: str = Field(min_length=2, max_length=150)
    email: Email
    password: str = Field(min_length=10, max_length=128)


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=128)
    org_id: UUID | None = None


class RefreshRequest(BaseModel):
    """Used by POST /auth/refresh and POST /auth/logout (refresh token in the body; open issue 5)."""

    refresh_token: str = Field(min_length=1)


class AcceptInviteRequest(BaseModel):
    token: str = Field(min_length=1)
    name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=10, max_length=128)


class AuthUser(BaseModel):
    id: UUID
    name: str
    email: Email


class AuthOrganization(BaseModel):
    id: UUID
    name: str


class AuthResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(default_factory=lambda: settings.access_token_minutes * 60)
    user: AuthUser
    organization: AuthOrganization
    role: Role


class MeResponse(BaseModel):
    user: AuthUser
    organization: AuthOrganization
    role: Role
