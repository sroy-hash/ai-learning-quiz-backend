import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


UserRole = Literal["super_admin", "admin", "trainer", "learner"]

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class SignupRequest(BaseModel):
    """Public signup payload. Role is always forced to 'learner' server-side."""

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


class UserAuthOut(BaseModel):
    """Safe public representation of a user (never includes password_hash)."""

    id: UUID
    full_name: str
    email: str
    role: str

    model_config = ConfigDict(from_attributes=True)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserAuthOut


class RoleUpdateRequest(BaseModel):
    role: UserRole
