import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


OrganizationPlan = Literal["free", "pro"]

# Lowercase alphanumeric words separated by single hyphens (no spaces or special chars)
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def validate_slug_format(value: str) -> str:
    if value != value.lower():
        raise ValueError("Slug must be lowercase.")
    if " " in value:
        raise ValueError("Slug must not contain spaces.")
    if not SLUG_PATTERN.match(value):
        raise ValueError(
            "Slug must use lowercase letters, numbers, and single hyphens only (e.g. 'abc-technologies')."
        )
    return value


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    slug: str = Field(min_length=1, max_length=120)
    plan: OrganizationPlan = "free"

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Organization name cannot be blank.")
        return cleaned

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, value: str) -> str:
        return validate_slug_format(value)


class OrganizationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    slug: str | None = Field(default=None, min_length=1, max_length=120)
    plan: OrganizationPlan | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Organization name cannot be blank.")
        return cleaned

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_slug_format(value)


class OrganizationResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    plan: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
