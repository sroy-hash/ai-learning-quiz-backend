"""Courses, topics and enrolments: Pydantic v2 request and response models. Owner: B2.

Field lists are agreed in days 1-2 and published through the generated OpenAPI file.
"""

from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CourseCreate(_In):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(None, max_length=5000)


class CourseUpdate(_In):
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=5000)

    @model_validator(mode="after")
    def title_not_null(self) -> Self:
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("title cannot be null")
        return self


class CourseOut(_Out):
    id: UUID
    title: str
    description: str | None
    created_by: UUID
    created_at: datetime


class TopicCreate(_In):
    title: str = Field(min_length=1, max_length=200)
    position: int | None = Field(None, ge=1, le=10000)


class TopicUpdate(_In):
    title: str | None = Field(None, min_length=1, max_length=200)
    position: int | None = Field(None, ge=1, le=10000)


class TopicOut(_Out):
    id: UUID
    course_id: UUID
    title: str
    position: int


class CourseDetail(CourseOut):
    topics: list[TopicOut]
    topic_count: int
    document_count: int
    quiz_count: int
    enrollment_count: int


class EnrollRequest(_In):
    user_ids: list[UUID] = Field(default_factory=list, max_length=500)
    all_learners: bool = False

    @model_validator(mode="after")
    def exactly_one(self) -> Self:
        if self.all_learners == bool(self.user_ids):
            raise ValueError("Send either user_ids or all_learners=true")
        return self


class EnrollmentOut(_Out):
    id: UUID
    course_id: UUID
    user_id: UUID
    enrolled_at: datetime


class LearnerOut(BaseModel):
    """What a trainer needs to pick learners to enrol; no account details."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: str
