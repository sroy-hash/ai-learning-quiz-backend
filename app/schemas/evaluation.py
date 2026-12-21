from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class EvalCaseCreate(BaseModel):
    question: str = Field(min_length=1)
    reference_answer: str = Field(min_length=1)
    reference_context: str | None = None

    @model_validator(mode="after")
    def validate_not_blank(self):
        if not self.question.strip():
            raise ValueError("question cannot be blank.")
        if not self.reference_answer.strip():
            raise ValueError("reference_answer cannot be blank.")
        return self


class EvalCaseOut(BaseModel):
    id: UUID
    course_id: UUID
    question: str
    reference_answer: str
    reference_context: str | None
    created_by: UUID | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EvaluationRunRequest(BaseModel):
    config: dict = Field(default_factory=dict)


class EvaluationResultOut(BaseModel):
    run_id: UUID
    case_id: UUID
    answer: str | None
    contexts: list | None
    metrics: dict | None
    error: str | None

    model_config = ConfigDict(from_attributes=True)


class EvaluationRunOut(BaseModel):
    id: UUID
    course_id: UUID | None
    job_id: UUID | None
    status: str
    config: dict | None
    metrics: dict | None
    created_by: UUID | None
    created_at: datetime
    finished_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class EvaluationRunDetail(EvaluationRunOut):
    results: list[EvaluationResultOut] = Field(default_factory=list)
