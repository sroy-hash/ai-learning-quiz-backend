from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class BaseQuestion(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    text: str = Field(min_length=1)
    explanation: str = Field(min_length=1)
    topic_id: UUID
    source_chunk_ids: list[UUID] = Field(min_length=1)


class MCQQuestion(BaseQuestion):
    type: Literal["mcq"]
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)


class FillBlankQuestion(BaseQuestion):
    type: Literal["fill_blank"]
    accepted_answers: list[str] = Field(min_length=1)


class GeneratedQuiz(BaseModel):
    questions: list[MCQQuestion | FillBlankQuestion]

class GeneratedMCQQuiz(BaseModel):
    questions: list[MCQQuestion]


class GeneratedFillBlankQuiz(BaseModel):
    questions: list[FillBlankQuestion]


def select_quiz_schema(
    mcq_count: int,
    fill_blank_count: int,
) -> type[BaseModel]:

    if mcq_count > 0 and fill_blank_count == 0:
        return GeneratedMCQQuiz

    if fill_blank_count > 0 and mcq_count == 0:
        return GeneratedFillBlankQuiz

    return GeneratedQuiz
