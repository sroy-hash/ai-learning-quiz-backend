"""Admin user and invitation contracts (single organisation)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

InviteRole = Literal["admin", "trainer", "learner"]
InvitationStatus = Literal["pending", "accepted", "revoked", "expired"]


class InvitationCreate(BaseModel):
    email: EmailStr
    role: InviteRole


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
    email_sent: bool
    delivery_mode: str = Field(description="'console' (dev only) or 'not_configured'")
    message: str


class UserOut(BaseModel):
    id: UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}
