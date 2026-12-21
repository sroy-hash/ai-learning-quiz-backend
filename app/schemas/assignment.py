from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


AssignmentStatus = Literal["draft", "published", "archived"]


class CriterionCreate(BaseModel):
    position: int | None = Field(default=None, ge=1)
    name: str = Field(min_length=1)
    description: str | None = None
    max_marks: Decimal = Field(gt=0)


class CriterionOut(BaseModel):
    id: UUID
    assignment_id: UUID
    position: int
    name: str
    description: str | None
    max_marks: Decimal

    model_config = ConfigDict(from_attributes=True)


class AssignmentCreate(BaseModel):
    title: str = Field(min_length=1)
    instructions: str = Field(min_length=1)
    tasks: list[str] = Field(default_factory=list)
    model_answer: str | None = None
    due_at: datetime | None = None
    criteria: list[CriterionCreate] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_title(self):
        if not self.title.strip():
            raise ValueError("Assignment title cannot be blank.")
        return self


class AssignmentUpdate(BaseModel):
    title: str | None = None
    instructions: str | None = None
    tasks: list[str] | None = None
    model_answer: str | None = None
    due_at: datetime | None = None
    criteria: list[CriterionCreate] | None = None


class AssignmentGenerateRequest(BaseModel):
    topics: list[UUID] = Field(default_factory=list)
    task_count: int = Field(default=3, ge=1, le=20)
    title: str | None = None


class AssignmentOut(BaseModel):
    id: UUID
    course_id: UUID
    title: str
    instructions: str
    tasks: list[str]
    status: str
    due_at: datetime | None
    created_by: UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AssignmentDetail(AssignmentOut):
    # Only included for Admin/Trainer; always None for Learners
    model_answer: str | None = None
    criteria: list[CriterionOut] = Field(default_factory=list)


class SubmissionCreate(BaseModel):
    text_answer: str | None = None
    file_path: str | None = None

    @model_validator(mode="after")
    def validate_has_content(self):
        has_text = bool(self.text_answer and self.text_answer.strip())
        has_file = bool(self.file_path and self.file_path.strip())
        if not has_text and not has_file:
            raise ValueError("Provide text_answer or file_path.")
        return self


class SubmissionScoreOut(BaseModel):
    criterion_id: UUID
    criterion_name: str | None = None
    max_marks: Decimal | None = None
    ai_score: Decimal | None = None
    ai_justification: str | None = None
    final_score: Decimal | None = None
    comment: str | None = None


class SubmissionOut(BaseModel):
    id: UUID
    assignment_id: UUID
    user_id: UUID
    learner_name: str | None = None
    text_answer: str | None
    file_path: str | None
    is_late: bool
    status: str
    ai_grade: dict | None
    final_marks: Decimal | None
    feedback: str | None
    graded_by: UUID | None
    submitted_at: datetime
    graded_at: datetime | None
    updated_at: datetime
    scores: list[SubmissionScoreOut] = Field(default_factory=list)
    grading_job_id: UUID | None = None

    model_config = ConfigDict(from_attributes=True)


class CriterionGradeUpdate(BaseModel):
    criterion_id: UUID
    final_score: Decimal = Field(ge=0)
    comment: str | None = None


class GradeUpdate(BaseModel):
    final_marks: Decimal = Field(ge=0)
    feedback: str | None = None
    criterion_scores: list[CriterionGradeUpdate] = Field(default_factory=list)
