from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


Difficulty = Literal["easy", "medium", "hard"]
QuizStatus = Literal["draft", "published", "archived"]
QuestionType = Literal["mcq", "fill_blank"]


class QuestionBase(BaseModel):
    topic_id: UUID | None = None
    type: QuestionType
    text: str = Field(min_length=1)
    options: list[str] | None = None
    correct_index: int | None = None
    accepted_answers: list[str] | None = None
    explanation: str | None = None
    difficulty: Difficulty = "medium"
    points: Decimal = Field(default=Decimal("1"), gt=0)

    @model_validator(mode="after")
    def validate_question_shape(self):
        if not self.text.strip():
            raise ValueError("Question text cannot be blank.")

        if self.type == "mcq":
            if self.options is None or len(self.options) != 4:
                raise ValueError("MCQ questions must have exactly 4 options.")
            if any(not opt or not opt.strip() for opt in self.options):
                raise ValueError("MCQ options cannot be blank.")
            if self.correct_index is None or not (0 <= self.correct_index <= 3):
                raise ValueError("MCQ correct_index must be between 0 and 3.")
            if self.accepted_answers is not None:
                raise ValueError("MCQ questions must not set accepted_answers.")

        elif self.type == "fill_blank":
            if not self.accepted_answers or len(self.accepted_answers) < 1:
                raise ValueError("fill_blank questions must have at least 1 accepted answer.")
            if any(not ans or not ans.strip() for ans in self.accepted_answers):
                raise ValueError("accepted_answers cannot contain blank entries.")
            if self.options is not None or self.correct_index is not None:
                raise ValueError("fill_blank questions must not set options or correct_index.")

        return self


class QuestionCreate(QuestionBase):
    position: int | None = Field(default=None, ge=1)


class QuestionUpdate(BaseModel):
    topic_id: UUID | None = None
    position: int | None = Field(default=None, ge=1)
    type: QuestionType | None = None
    text: str | None = None
    options: list[str] | None = None
    correct_index: int | None = None
    accepted_answers: list[str] | None = None
    explanation: str | None = None
    difficulty: Difficulty | None = None
    points: Decimal | None = Field(default=None, gt=0)


class QuestionOut(BaseModel):
    id: UUID
    quiz_id: UUID
    course_id: UUID
    topic_id: UUID | None
    position: int
    type: str
    text: str
    options: list[str] | None
    correct_index: int | None
    accepted_answers: list[str] | None
    explanation: str | None
    difficulty: str
    points: Decimal
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class QuestionRegenerateRequest(BaseModel):
    hint: str | None = None


class QuizCreate(BaseModel):
    title: str = Field(min_length=1)
    description: str | None = None
    difficulty: Difficulty = "medium"
    time_limit_minutes: int | None = Field(default=None, gt=0)
    due_at: datetime | None = None

    @model_validator(mode="after")
    def validate_title(self):
        if not self.title.strip():
            raise ValueError("Quiz title cannot be blank.")
        return self


class QuizUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    difficulty: Difficulty | None = None
    time_limit_minutes: int | None = Field(default=None, gt=0)
    due_at: datetime | None = None


class QuizGenerateRequest(BaseModel):
    topics: list[UUID] = Field(default_factory=list)
    mcq_count: int = Field(default=4, ge=0, le=50)
    fill_blank_count: int = Field(default=1, ge=0, le=50)
    difficulty: Difficulty = "medium"
    title: str | None = None

    @model_validator(mode="after")
    def validate_total_count(self):
        if self.mcq_count + self.fill_blank_count < 1:
            raise ValueError("Total question count must be at least 1.")
        return self


class QuizOut(BaseModel):
    id: UUID
    course_id: UUID
    title: str
    description: str | None
    difficulty: str
    status: str
    time_limit_minutes: int | None
    due_at: datetime | None
    published_at: datetime | None
    created_by: UUID | None
    created_at: datetime
    updated_at: datetime
    question_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class QuizDetail(QuizOut):
    questions: list[QuestionOut] = Field(default_factory=list)
