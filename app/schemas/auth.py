"""Authentication: Pydantic v2 request and response models aligned to ``01_schema.sql`` v2."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from app.core.config import settings

Email = Annotated[EmailStr, AfterValidator(str.lower)]
Role = Literal["super_admin", "admin", "trainer", "learner"]


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class AcceptInviteRequest(BaseModel):
    token: str = Field(min_length=1)
    name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=10, max_length=128)


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=150)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: Email


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=1, max_length=2000)
    password: str = Field(min_length=10, max_length=128)


class AuthUser(BaseModel):
    id: UUID
    name: str
    email: Email
    role: Role


class AuthResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(default_factory=lambda: settings.access_token_minutes * 60)
    user: AuthUser
    role: Role


class MeResponse(BaseModel):
    user: AuthUser
    role: Role
