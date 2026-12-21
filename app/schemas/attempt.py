from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class LearnerQuestionOut(BaseModel):
    """Question representation sent to learners during an active attempt (answers hidden)."""

    id: UUID
    position: int
    type: str
    text: str
    options: list[str] | None = None
    difficulty: str
    points: Decimal


class AttemptStart(BaseModel):
    id: UUID
    quiz_id: UUID
    status: str
    question_order: list[UUID]
    started_at: datetime
    expires_at: datetime | None
    questions: list[LearnerQuestionOut]


class AnswerItem(BaseModel):
    question_id: UUID
    answer: Any


class AnswerSave(BaseModel):
    answers: list[AnswerItem] = Field(min_length=1)


class AttemptQuestionResult(BaseModel):
    question_id: UUID
    type: str
    text: str
    options: list[str] | None = None
    submitted_answer: Any = None
    is_correct: bool | None = None
    points_awarded: Decimal | None = None
    max_points: Decimal
    correct_index: int | None = None
    accepted_answers: list[str] | None = None
    explanation: str | None = None


class AttemptResult(BaseModel):
    id: UUID
    quiz_id: UUID
    user_id: UUID
    status: str
    started_at: datetime
    expires_at: datetime | None
    submitted_at: datetime | None
    is_late: bool = False
    score: Decimal | None = None
    max_score: Decimal | None = None
    questions: list[AttemptQuestionResult] = Field(default_factory=list)


class AttemptSummary(BaseModel):
    id: UUID
    quiz_id: UUID
    quiz_title: str | None = None
    user_id: UUID
    learner_name: str | None = None
    status: str
    started_at: datetime
    submitted_at: datetime | None
    score: Decimal | None
    max_score: Decimal | None

    model_config = ConfigDict(from_attributes=True)
