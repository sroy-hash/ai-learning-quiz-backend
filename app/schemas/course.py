from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


CourseStatus = Literal["active", "archived"]


class TopicCreate(BaseModel):
    title: str = Field(min_length=1)
    position: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def validate_title(self):
        if not self.title.strip():
            raise ValueError("Topic title cannot be blank.")
        return self


class TopicUpdate(BaseModel):
    title: str | None = None
    position: int | None = Field(default=None, ge=1)


class TopicOut(BaseModel):
    id: UUID
    course_id: UUID
    title: str
    position: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CourseCreate(BaseModel):
    title: str = Field(min_length=1)
    description: str | None = None

    @model_validator(mode="after")
    def validate_title(self):
        if not self.title.strip():
            raise ValueError("Course title cannot be blank.")
        return self


class CourseUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    status: CourseStatus | None = None


class CourseOut(BaseModel):
    id: UUID
    title: str
    description: str | None
    status: str
    created_by: UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CourseCounts(BaseModel):
    topics: int = 0
    documents: int = 0
    quizzes: int = 0
    assignments: int = 0
    enrollments: int = 0


class CourseDetail(CourseOut):
    topics: list[TopicOut] = Field(default_factory=list)
    counts: CourseCounts


class EnrollRequest(BaseModel):
    user_ids: list[UUID] = Field(default_factory=list)
    all_learners: bool = False

    @model_validator(mode="after")
    def validate_choice(self):
        if not self.all_learners and len(self.user_ids) == 0:
            raise ValueError("Provide user_ids or set all_learners=true.")
        return self


class EnrollmentOut(BaseModel):
    id: UUID
    course_id: UUID
    user_id: UUID
    learner_name: str | None = None
    learner_email: str | None = None
    enrolled_by: UUID | None
    enrolled_at: datetime

    model_config = ConfigDict(from_attributes=True)
