from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.auth import EMAIL_PATTERN


# DB constraint invitations_role_check allows only admin, trainer, learner (never super_admin)
InvitationRole = Literal["admin", "trainer", "learner"]
InvitationStatus = Literal["pending", "accepted", "revoked", "expired"]


class UserOut(BaseModel):
    """Safe administrative user listing output (never exposes password_hash or tokens)."""

    id: UUID
    full_name: str
    email: str
    role: str
    is_active: bool
    organisation: UUID
    organisation_name: str | None = None
    last_login_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InvitationCreate(BaseModel):
    """Create a user invitation. Extra fields like organisation/invited_by are ignored."""

    email: str = Field(min_length=3, max_length=320)
    role: InvitationRole = "learner"

    model_config = ConfigDict(extra="ignore")

    @model_validator(mode="after")
    def normalize_and_validate_email(self):
        cleaned = self.email.strip().lower()
        if not EMAIL_PATTERN.match(cleaned):
            raise ValueError("Invalid email address format.")
        self.email = cleaned
        return self


class InvitationOut(BaseModel):
    """Safe invitation record (never exposes raw token or token_hash)."""

    id: UUID
    email: str
    role: str
    invited_by: UUID | None = None
    status: InvitationStatus
    expires_at: datetime
    accepted_at: datetime | None = None
    accepted_user_id: UUID | None = None
    revoked_at: datetime | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InvitationCreateResponse(InvitationOut):
    """Response returned when creating an invitation, reporting honest email delivery status."""

    email_sent: bool
    delivery_mode: str
    message: str
