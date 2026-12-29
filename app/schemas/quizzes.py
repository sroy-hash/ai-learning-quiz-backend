"""Quizzes and questions: Pydantic v2 request and response models. Owner: B2.

Field lists are agreed in days 1-2 and published through the generated OpenAPI file.
"""

import re
from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

Difficulty = Literal["easy", "medium", "hard"]
QuizStatus = Literal["draft", "published", "archived"]
QuestionType = Literal["mcq", "fill_blank"]
Text = Annotated[str, Field(min_length=1, max_length=500)]


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class QuestionCreate(_In):
    type: QuestionType
    text: str = Field(min_length=1, max_length=2000)
    topic_id: UUID | None = None
    options: list[Text] | None = None
    correct_index: int | None = Field(None, ge=0, le=3)
    accepted_answers: list[Text] | None = Field(None, max_length=20)
    explanation: str | None = Field(None, max_length=4000)
    points: float = Field(1, gt=0, le=100, multiple_of=0.01)

    @model_validator(mode="after")
    def shape_matches_type(self) -> Self:
        if self.type == "mcq":
            if not self.options or len(self.options) != 4 or len({o.casefold() for o in self.options}) != 4:
                raise ValueError("mcq needs exactly 4 different options")
            if self.correct_index is None or self.accepted_answers is not None:
                raise ValueError("mcq needs correct_index and no accepted_answers")
        elif not self.accepted_answers or self.options is not None or self.correct_index is not None:
            raise ValueError("fill_blank needs accepted_answers only")
        elif len(re.findall(r"_{2,}", self.text)) != 1:
            raise ValueError("The sentence needs exactly one gap, written as ____")
        return self


class QuestionUpdate(QuestionCreate):
    """PUT replaces the whole question."""


class SourcePassage(BaseModel):
    """The course material a question was written from."""

    chunk_id: UUID
    document: str
    page: int | None
    content: str


class QuestionOut(_Out):
    id: UUID
    quiz_id: UUID
    topic_id: UUID | None
    position: int
    type: QuestionType
    text: str
    options: list[str] | None
    correct_index: int | None
    accepted_answers: list[str] | None
    explanation: str | None
    points: float
    sources: list[SourcePassage] = []


class QuizUpdate(_In):
    """PUT replaces the editable quiz fields."""

    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(None, max_length=5000)
    difficulty: Difficulty = "medium"
    time_limit_minutes: int | None = Field(None, ge=1, le=600)
    due_at: AwareDatetime | None = None


class QuizCreate(QuizUpdate):
    """A hand-written quiz: starts as an empty draft, questions are added afterwards."""


class QuizOut(_Out):
    id: UUID
    course_id: UUID
    title: str
    description: str | None
    difficulty: Difficulty
    status: QuizStatus
    time_limit_minutes: int | None
    due_at: datetime | None
    published_at: datetime | None
    created_at: datetime


class QuizDetail(QuizOut):
    # Learners have answered it: only the wording may still change.
    locked: bool = False
    questions: list[QuestionOut]


class QuestionCounts(_In):
    mcq: int = Field(0, ge=0, le=50)
    fill_blank: int = Field(0, ge=0, le=50)

    @model_validator(mode="after")
    def some(self) -> Self:
        if not 1 <= self.mcq + self.fill_blank <= 50:
            raise ValueError("Ask for 1 to 50 questions in total")
        return self


class QuizGenerateRequest(_In):
    # No topic: all material of the course. No file: every file of those topics.
    topic_ids: list[UUID] = Field([], max_length=50)
    document_ids: list[UUID] = Field([], max_length=50)
    title: str = Field("", max_length=200)
    question_counts: QuestionCounts
    difficulty: Difficulty = "medium"


class QuestionOrder(_In):
    question_ids: list[UUID] = Field(min_length=1, max_length=200)


class RegenerateRequest(_In):
    hint: str | None = Field(None, max_length=500)
