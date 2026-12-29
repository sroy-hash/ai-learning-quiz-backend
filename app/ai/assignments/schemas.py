"""Pydantic schemas and repository contracts for AI assignment generation and evaluation.

These contracts intentionally avoid assuming backend database columns, grading
weights, or submission API routes. Trainers/callers supply the rubric criteria
and learning objectives explicitly.
"""
from __future__ import annotations

from typing import Any, Literal, Protocol, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T", bound=BaseModel)


class RubricCriterion(BaseModel):
    """One trainer-supplied grading criterion."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    max_points: float = Field(gt=0)


class AssignmentTask(BaseModel):
    """A single source-grounded task inside an assignment."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    expected_solution_points: list[str] = Field(min_length=1)
    max_marks: float | None = Field(default=None, gt=0)
    topic_id: UUID
    source_chunk_ids: list[UUID] = Field(min_length=1)


def task_text(raw: Any, position: int = 1) -> tuple[str, str]:
    """Title and prompt of a stored task. Seeded or hand-written rows may hold plain text instead of an object."""
    if not isinstance(raw, dict):
        return f"Task {position}", str(raw)
    prompt = raw.get("prompt") or raw.get("description") or raw.get("question") or ""
    return str(raw.get("title") or f"Task {position}"), str(prompt)


class GeneratedAssignment(BaseModel):
    """Structured output returned by assignment generation."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1)
    instructions: str = Field(min_length=1)
    difficulty: Literal["easy", "medium", "hard"]
    learning_objectives: list[str] = Field(min_length=1)
    tasks: list[AssignmentTask] = Field(min_length=1)
    rubric: list[RubricCriterion] = Field(min_length=1)


class AssignmentDraft(BaseModel):
    """Compact LLM-facing assignment draft without echoing the supplied rubric."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1)
    instructions: str = Field(min_length=1)
    tasks: list[AssignmentTask] = Field(min_length=1)


class RubricDraft(BaseModel):
    """Compact LLM-facing rubric draft used only when caller omits a rubric."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    rubric: list[RubricCriterion] = Field(min_length=1)


class ObjectiveRelevance(BaseModel):
    """Whether a learning objective belongs to the subject of the material."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    material_topic: str
    related: Literal["yes", "no"]


class CriterionEvaluation(BaseModel):
    """AI-suggested score and rationale for one rubric criterion."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    criterion_name: str = Field(min_length=1)
    awarded_points: float = Field(ge=0)
    max_points: float = Field(gt=0)
    rationale: str = Field(min_length=1)


class AssignmentEvaluation(BaseModel):
    """Structured AI feedback for a learner submission against a rubric.

    Separates AI feedback generation from final grade persistence; the backend
    decides whether/when a trainer approves and records a final grade.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    criterion_scores: list[CriterionEvaluation] = Field(min_length=1)
    total_points: float = Field(ge=0)
    max_points: float = Field(gt=0)
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    overall_feedback: str = Field(min_length=1)


class AssignmentLLMClient(Protocol):
    """Structured LLM dependency interface (backed by ``app.ai.llm.chat``)."""

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        caller: str,
    ) -> T: ...


class AssignmentRepository(Protocol):
    """Persistence boundary for draft assignments and AI evaluation feedback."""

    async def save_assignment(
        self,
        *,
        course_id: UUID,
        created_by: UUID,
        assignment: GeneratedAssignment,
        status: Literal["draft"] = "draft",
    ) -> UUID: ...

    async def save_evaluation_feedback(
        self,
        *,
        course_id: UUID,
        assignment_id: UUID,
        submission_id: UUID,
        evaluation: AssignmentEvaluation,
    ) -> UUID: ...
