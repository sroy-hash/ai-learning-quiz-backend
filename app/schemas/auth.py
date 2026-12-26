import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


UserRole = Literal["super_admin", "admin", "trainer", "learner"]

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class OrganizationSummary(BaseModel):
    """Safe summary of a user's linked organisation."""

    id: UUID
    name: str
    slug: str
    plan: str

    model_config = ConfigDict(from_attributes=True)


class SignupRequest(BaseModel):
    """Public signup payload. Role is always forced to 'learner' and org to Nisum server-side."""

    full_name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)

    model_config = ConfigDict(extra="ignore")

    @model_validator(mode="after")
    def validate_fields(self):
        cleaned_name = self.full_name.strip()
        if not cleaned_name:
            raise ValueError("full_name cannot be blank.")
        cleaned_email = self.email.strip().lower()
        if not EMAIL_PATTERN.match(cleaned_email):
            raise ValueError("Invalid email address format.")
        self.full_name = cleaned_name
        self.email = cleaned_email
        return self


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def normalize_email(self):
        self.email = self.email.strip().lower()
        return self


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=512)

    @model_validator(mode="after")
    def strip_token(self):
        cleaned = self.refresh_token.strip()
        if not cleaned:
            raise ValueError("refresh_token cannot be blank.")
        self.refresh_token = cleaned
        return self


class AcceptInviteRequest(BaseModel):
    """Accept an invitation. Role and organisation are always taken from the server record."""

    token: str = Field(min_length=16, max_length=512)
    full_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=128)
    email: str | None = Field(default=None, min_length=3, max_length=320)

    model_config = ConfigDict(extra="ignore")

    @model_validator(mode="after")
    def validate_fields(self):
        cleaned_token = self.token.strip()
        if not cleaned_token:
            raise ValueError("token cannot be blank.")
        cleaned_name = self.full_name.strip()
        if not cleaned_name:
            raise ValueError("full_name cannot be blank.")
        self.token = cleaned_token
        self.full_name = cleaned_name
        if self.email is not None:
            cleaned_email = self.email.strip().lower()
            if not EMAIL_PATTERN.match(cleaned_email):
                raise ValueError("Invalid email address format.")
            self.email = cleaned_email
        return self


class UserAuthOut(BaseModel):
    """Safe public representation of a user (never includes password_hash)."""

    id: UUID
    full_name: str
    email: str
    role: str
    organisation: UUID | None = None
    is_active: bool = True

    model_config = ConfigDict(from_attributes=True)


class AuthResponse(BaseModel):
    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"
    expires_in: int = 1800
    user: UserAuthOut


class MeResponse(BaseModel):
    """Authenticated user profile returned by GET /api/v1/auth/me."""

    id: UUID
    full_name: str
    email: str
    role: str
    is_active: bool
    organisation: OrganizationSummary | None = None
    last_login_at: datetime | None = None
    created_at: datetime


class RoleUpdateRequest(BaseModel):
    role: UserRole

    model_config = ConfigDict(extra="forbid")
