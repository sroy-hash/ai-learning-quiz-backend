"""Evaluation schemas and documented RAGAS targets.

Never hard-code or fabricate scores. Optional model-based or RAGAS metrics
default to ``None`` and ``status="not_measured"`` until actually executed.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

RAGAS_TARGETS: dict[str, float] = {
    "faithfulness": 0.85,
    "answer_relevancy": 0.85,
    "context_precision": 0.70,
    "context_recall": 0.70,
}


class QuizEvalMetrics(BaseModel):
    total_quizzes: int
    count_accuracy_rate: float
    structural_validity_rate: float
    source_grounding_rate: float
    duplicate_rate: float
    repair_success_rate: Optional[float] = None
    semantic_answer_correctness: Optional[float] = None
    semantic_status: Literal["measured", "not_measured"] = "not_measured"


class TutorEvalMetrics(BaseModel):
    total_samples: int
    citation_validity_rate: float
    unsupported_refusal_rate: Optional[float] = None
    faithfulness: Optional[float] = None
    answer_relevancy: Optional[float] = None
    context_precision: Optional[float] = None
    context_recall: Optional[float] = None
    ragas_status: Literal["measured", "not_measured"] = "not_measured"
    ragas_note: str = ""
    targets: dict[str, float] = Field(default_factory=lambda: dict(RAGAS_TARGETS))


class AssignmentEvalMetrics(BaseModel):
    total_assignments: int
    source_grounding_rate: float
    rubric_consistency_rate: float
    task_count_accuracy_rate: float
    feedback_quality: Optional[float] = None
    semantic_status: Literal["measured", "not_measured"] = "not_measured"
