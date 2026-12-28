"""Admin user and invitation contracts (single organisation)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

UserRole = Literal["super_admin", "admin", "trainer", "learner"]
InviteRole = Literal["admin", "trainer", "learner"]
InvitationStatus = Literal["pending", "accepted", "revoked", "expired"]


class InvitationCreate(BaseModel):
    email: EmailStr
    role: InviteRole = "learner"
    expires_in_days: int | None = Field(default=None, ge=1, le=30)


class UserRoleUpdate(BaseModel):
    role: UserRole


class InvitationOut(BaseModel):
    id: UUID
    email: str
    role: str
    invited_by: UUID | None
    status: InvitationStatus
    expires_at: datetime
    accepted_at: datetime | None
    accepted_user_id: UUID | None
    revoked_at: datetime | None
    created_at: datetime


class InvitationCreateResponse(InvitationOut):
    """Returned once, to the inviting admin only, who shares the link when no email was sent."""

    invite_token: str
    invite_path: str
    email_sent: bool
    email_error: str | None = None


class UserOut(BaseModel):
    id: UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class PasswordResetLink(BaseModel):
    """Shown once to the admin, who passes it on."""

    reset_token: str
    reset_path: str
    expires_at: datetime
