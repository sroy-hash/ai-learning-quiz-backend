"""Attempts and marking: Pydantic v2 request and response models. Owner: B2.

Field lists are agreed in days 1-2 and published through the generated OpenAPI file.
"""

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.quizzes import SourcePassage


class AnswerItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: UUID
    selected_index: int | None = Field(None, ge=0, le=3)
    text: str | None = Field(None, max_length=500)

    @model_validator(mode="after")
    def exactly_one(self) -> Self:
        if (self.selected_index is None) == (self.text is None):
            raise ValueError("Send exactly one of selected_index or text")
        return self


class AnswerSave(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: list[AnswerItem] = Field(min_length=1, max_length=200)


class AttemptQuestion(BaseModel):
    """What a learner sees before submitting: no correct answer, no explanation."""

    id: UUID
    type: Literal["mcq", "fill_blank"]
    text: str
    options: list[str] | None
    points: float


class AttemptStart(BaseModel):
    id: UUID
    quiz_id: UUID
    started_at: datetime
    time_limit_minutes: int | None
    due_at: datetime | None
    # Counted by the server, so a computer with a wrong clock still shows the right time. Null: no limit.
    seconds_left: int | None = None
    questions: list[AttemptQuestion]


class QuestionResult(AttemptQuestion):
    """The result fields stay null while the attempt is in progress."""

    answer: dict[str, int | str] | None = None
    is_correct: bool | None = None
    points_awarded: float | None = None
    correct_index: int | None = None
    accepted_answers: list[str] | None = None
    explanation: str | None = None
    sources: list[SourcePassage] = []


class AttemptSummary(BaseModel):
    id: UUID
    quiz_id: UUID
    quiz_title: str
    user_id: UUID
    status: Literal["in_progress", "submitted"]
    started_at: datetime
    submitted_at: datetime | None
    score: float | None
    max_score: float | None
    is_late: bool
    seconds_left: int | None = None


class AttemptResult(AttemptSummary):
    questions: list[QuestionResult]
