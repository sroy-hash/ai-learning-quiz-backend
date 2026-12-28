"""Opt-in RAGAS evaluation harness compatible with Q1's ``eval_cases`` shape.

Matches ``01_schema.sql``:
- Input cases: ``case_id``, ``question``, ``reference_answer``, ``reference_context``
- Per-case output rows (``evaluation_results``): ``case_id``, ``answer``, ``contexts``,
  ``metrics``, ``error``
- Aggregate run record (``evaluation_runs``): ``status``, ``config``, ``metrics``

Never fabricates metrics when ``RUN_EVAL_LLM=1`` or the optional ``ragas`` package
is absent. Accepts an injectable ``ragas_evaluator`` callable for deterministic testing.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.ai.evaluation.metrics import check_ragas_availability
from app.ai.evaluation.schemas import RAGAS_TARGETS
from app.ai.tutor.schemas import TutorResult


class EvalCaseInput(BaseModel):
    """Row shape matching ``eval_cases`` in ``01_schema.sql``."""

    case_id: str
    question: str
    reference_answer: str
    reference_context: str | None = None


class EvalCaseResultRow(BaseModel):
    """Row shape matching ``evaluation_results`` in ``01_schema.sql``."""

    case_id: str
    answer: str | None = None
    contexts: list[str] = Field(default_factory=list)
    metrics: dict[str, float] | None = None
    error: str | None = None


class EvaluationRunOutput(BaseModel):
    """Aggregate shape matching ``evaluation_runs`` in ``01_schema.sql``."""

    status: Literal["completed", "not_measured", "failed"]
    reason: str = ""
    config: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, float] | None = None
    targets: dict[str, float] = Field(default_factory=lambda: dict(RAGAS_TARGETS))
    results: list[EvalCaseResultRow] = Field(default_factory=list)


RagasEvaluator = Callable[
    [list[dict[str, Any]]],
    Awaitable[tuple[dict[str, float], list[dict[str, float]]]],
]


async def run_ragas_evaluation(
    cases: Sequence[EvalCaseInput],
    *,
    tutor_runner: Callable[[str], Awaitable[tuple[TutorResult, list[str]]]],
    config: dict[str, Any] | None = None,
    ragas_evaluator: RagasEvaluator | None = None,
) -> EvaluationRunOutput:
    """Execute opt-in RAGAS evaluation over Q1's ``eval_cases``.

    Returns ``status="not_measured"`` with ``metrics=None`` whenever
    ``ragas_evaluator`` is omitted and ``RUN_EVAL_LLM=1`` / ``ragas`` are absent.
    """
    if not cases:
        raise ValueError("At least one evaluation case is required.")

    if ragas_evaluator is None:
        ready, reason = check_ragas_availability()
        if not ready:
            return EvaluationRunOutput(
                status="not_measured",
                reason=reason,
                config=dict(config or {}),
                metrics=None,
                results=[],
            )

    rows: list[EvalCaseResultRow] = []
    scoring_payload: list[dict[str, Any]] = []
    scoring_indices: list[int] = []

    for case in cases:
        try:
            tutor_result, contexts = await tutor_runner(case.question)
            rows.append(
                EvalCaseResultRow(
                    case_id=case.case_id,
                    answer=tutor_result.answer,
                    contexts=list(contexts),
                )
            )
            scoring_indices.append(len(rows) - 1)
            scoring_payload.append(
                {
                    "question": case.question,
                    "answer": tutor_result.answer,
                    "contexts": list(contexts),
                    "ground_truth": case.reference_answer,
                }
            )
        except Exception as exc:
            rows.append(
                EvalCaseResultRow(
                    case_id=case.case_id,
                    error=type(exc).__name__,
                )
            )

    if not scoring_payload:
        return EvaluationRunOutput(
            status="failed",
            reason="All evaluation cases failed before scoring.",
            config=dict(config or {}),
            metrics=None,
            results=rows,
        )

    if ragas_evaluator is not None:
        agg_metrics, per_case_metrics = await ragas_evaluator(scoring_payload)
    else:
        # Optional dependency imported lazily only when RUN_EVAL_LLM=1 and ragas installed.
        agg_metrics, per_case_metrics = _invoke_installed_ragas(scoring_payload)

    for idx, case_metric in zip(scoring_indices, per_case_metrics, strict=True):
        rows[idx].metrics = dict(case_metric)

    return EvaluationRunOutput(
        status="completed",
        config=dict(config or {}),
        metrics=dict(agg_metrics),
        results=rows,
    )


def _invoke_installed_ragas(
    payload: list[dict[str, Any]],
) -> tuple[dict[str, float], list[dict[str, float]]]:
    """Run the installed ``ragas`` library when explicitly enabled."""
    from datasets import Dataset  # type: ignore[import-not-found]
    from ragas import evaluate  # type: ignore[import-not-found]
    from ragas.metrics import (  # type: ignore[import-not-found]
        answer_relevancy,
        context_precision,
        context_recall,
        faithfulness,
    )

    dataset = Dataset.from_list(payload)
    result = evaluate(
        dataset,
        metrics=[faithfulness, answer_relevancy, context_precision, context_recall],
    )
    frame = result.to_pandas()
    metric_keys = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")
    per_case = [
        {k: float(row[k]) for k in metric_keys if k in row}
        for _, row in frame.iterrows()
    ]
    aggregate = {
        k: round(sum(c[k] for c in per_case if k in c) / len(per_case), 4)
        for k in metric_keys
        if any(k in c for c in per_case)
    }
    return aggregate, per_case
