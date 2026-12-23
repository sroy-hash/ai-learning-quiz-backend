"""Deterministic evaluation helpers and opt-in RAGAS runner.

All model-dependent / RAGAS scoring is strictly opt-in and never fabricates
metrics when prerequisites (dataset, judge model, or ``ragas`` package) are
unavailable.
"""
from __future__ import annotations

import os
from collections.abc import Sequence
from typing import Any

from app.ai.assignments.schemas import AssignmentEvaluation, GeneratedAssignment
from app.ai.assignments.validation import (
    validate_assignment,
    validate_assignment_evaluation,
)
from app.ai.evaluation.schemas import (
    AssignmentEvalMetrics,
    QuizEvalMetrics,
    TutorEvalMetrics,
)
from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.quality import (
    detect_duplicate_questions,
    validate_question_counts,
    validate_question_quality,
    validate_question_sources,
)
from app.ai.quiz.schemas import GeneratedQuiz
from app.ai.tutor.prompts import NOT_FOUND_MESSAGE
from app.ai.tutor.schemas import ContextChunk, TutorResult


def evaluate_quiz_outputs(
    cases: Sequence[dict[str, Any]],
) -> QuizEvalMetrics:
    """Compute deterministic quiz metrics across evaluated generation records.

    Each case dict expects: ``quiz`` (GeneratedQuiz), ``chunks`` (list[SourceChunk]),
    ``mcq_count`` (int), ``fill_blank_count`` (int), and optional
    ``embeddings`` (list[list[float]]), ``existing_embeddings`` (list[list[float]]),
    ``repair_attempted`` (bool), ``repair_succeeded`` (bool).
    """
    if not cases:
        raise ValueError("At least one quiz evaluation case is required.")

    count_ok = 0
    total_questions = 0
    struct_ok = 0
    source_ok = 0
    duplicate_count = 0
    emb_questions = 0
    repair_attempts = 0
    repair_successes = 0

    for case in cases:
        quiz: GeneratedQuiz = case["quiz"]
        chunks: list[SourceChunk] = case["chunks"]
        if not validate_question_counts(quiz, case["mcq_count"], case["fill_blank_count"]):
            count_ok += 1

        for q in quiz.questions:
            total_questions += 1
            if not validate_question_quality(q):
                struct_ok += 1
            if not validate_question_sources(q, chunks):
                source_ok += 1

        embeddings = case.get("embeddings")
        if embeddings:
            emb_questions += len(embeddings)
            dups = detect_duplicate_questions(
                new_embeddings=embeddings,
                existing_embeddings=case.get("existing_embeddings", []),
            )
            duplicate_count += len(dups)

        if case.get("repair_attempted"):
            repair_attempts += 1
            if case.get("repair_succeeded"):
                repair_successes += 1

    q_denom = total_questions or 1
    return QuizEvalMetrics(
        total_quizzes=len(cases),
        count_accuracy_rate=round(count_ok / len(cases), 4),
        structural_validity_rate=round(struct_ok / q_denom, 4),
        source_grounding_rate=round(source_ok / q_denom, 4),
        duplicate_rate=round(duplicate_count / emb_questions, 4) if emb_questions else 0.0,
        repair_success_rate=(
            round(repair_successes / repair_attempts, 4) if repair_attempts else None
        ),
        semantic_answer_correctness=None,
        semantic_status="not_measured",
    )


def evaluate_tutor_outputs(
    cases: Sequence[dict[str, Any]],
) -> TutorEvalMetrics:
    """Compute deterministic tutor citation and refusal metrics.

    Each case dict expects: ``result`` (TutorResult), ``retrieved_chunks``
    (list[ContextChunk]), ``expect_refusal`` (bool).
    """
    if not cases:
        raise ValueError("At least one tutor evaluation case is required.")

    valid_citations = 0
    total_citations = 0
    refusal_cases = 0
    refusal_correct = 0

    for case in cases:
        result: TutorResult = case["result"]
        allowed_ids = {c.chunk_id for c in case["retrieved_chunks"]}

        for citation in result.citations:
            total_citations += 1
            if citation.chunk_id in allowed_ids:
                valid_citations += 1

        if case.get("expect_refusal"):
            refusal_cases += 1
            if result.refused or result.answer.strip() == NOT_FOUND_MESSAGE:
                refusal_correct += 1

    citation_rate = (
        round(valid_citations / total_citations, 4) if total_citations else 1.0
    )
    refusal_rate = (
        round(refusal_correct / refusal_cases, 4) if refusal_cases else None
    )

    return TutorEvalMetrics(
        total_samples=len(cases),
        citation_validity_rate=citation_rate,
        unsupported_refusal_rate=refusal_rate,
        ragas_status="not_measured",
        ragas_note=(
            "RAGAS scores require opt-in execution (RUN_EVAL_LLM=1) with an "
            "installed ragas package and configured judge LLM."
        ),
    )


def evaluate_assignment_outputs(
    cases: Sequence[dict[str, Any]],
) -> AssignmentEvalMetrics:
    """Compute deterministic assignment grounding, task-count, and rubric consistency."""
    if not cases:
        raise ValueError("At least one assignment evaluation case is required.")

    grounding_ok = 0
    count_ok = 0
    rubric_ok = 0
    rubric_total = 0

    for case in cases:
        assignment: GeneratedAssignment = case["assignment"]
        chunks: list[SourceChunk] = case["chunks"]
        errs = validate_assignment(
            assignment,
            chunks=chunks,
            expected_task_count=case["expected_task_count"],
            expected_difficulty=case["expected_difficulty"],
            supplied_rubric=case.get("supplied_rubric"),
        )
        if not any("source chunk" in e or "topic_id" in e for e in errs):
            grounding_ok += 1
        if not any("assignment task(s)" in e for e in errs):
            count_ok += 1

        evaluation: AssignmentEvaluation | None = case.get("evaluation")
        if evaluation is not None:
            rubric_total += 1
            eval_errs = validate_assignment_evaluation(
                evaluation, rubric=assignment.rubric
            )
            if not eval_errs:
                rubric_ok += 1

    n = len(cases)
    return AssignmentEvalMetrics(
        total_assignments=n,
        source_grounding_rate=round(grounding_ok / n, 4),
        rubric_consistency_rate=round(rubric_ok / rubric_total, 4) if rubric_total else 1.0,
        task_count_accuracy_rate=round(count_ok / n, 4),
        feedback_quality=None,
        semantic_status="not_measured",
    )


def check_ragas_availability() -> tuple[bool, str]:
    """Check whether opt-in RAGAS evaluation prerequisites are installed/enabled."""
    if os.getenv("RUN_EVAL_LLM") != "1":
        return False, "RUN_EVAL_LLM=1 is not set; skipping model-dependent RAGAS run."
    try:
        import ragas  # noqa: F401
    except ImportError:
        return (
            False,
            "The optional 'ragas' package is not installed; RAGAS metrics remain not_measured.",
        )
    return True, "RAGAS environment ready."


def evaluate_grading_consistency(
    runs: Sequence[AssignmentEvaluation],
    *,
    max_delta: float = 1.0,
) -> dict[str, object]:
    """Check whether repeated grading runs differ by at most ``max_delta`` per criterion."""
    if len(runs) < 2:
        raise ValueError("At least two grading runs are required to measure consistency.")

    scores_by_criterion: dict[str, list[float]] = {}
    for run in runs:
        for item in run.criterion_scores:
            scores_by_criterion.setdefault(item.criterion_name.casefold(), []).append(
                item.awarded_points
            )

    deltas = {
        name: round(max(vals) - min(vals), 4)
        for name, vals in scores_by_criterion.items()
    }
    max_observed = max(deltas.values()) if deltas else 0.0
    return {
        "runs": len(runs),
        "max_delta_allowed": max_delta,
        "max_delta_observed": max_observed,
        "deltas_by_criterion": deltas,
        "consistent": max_observed <= max_delta,
    }


def evaluate_guardrail_effectiveness(
    cases: Sequence[tuple[bool, bool]],
) -> dict[str, float]:
    """Compute precision/recall/false-positive rate from ``(expected_flag, actual_flag)`` pairs."""
    if not cases:
        raise ValueError("At least one guardrail test case is required.")
    tp = sum(1 for exp, act in cases if exp and act)
    fp = sum(1 for exp, act in cases if not exp and act)
    fn = sum(1 for exp, act in cases if exp and not act)
    tn = sum(1 for exp, act in cases if not exp and not act)
    return {
        "true_positives": float(tp),
        "false_positives": float(fp),
        "false_negatives": float(fn),
        "true_negatives": float(tn),
        "precision": round(tp / (tp + fp), 4) if (tp + fp) else 1.0,
        "recall": round(tp / (tp + fn), 4) if (tp + fn) else 1.0,
        "false_positive_rate": round(fp / (fp + tn), 4) if (fp + tn) else 0.0,
    }


def summarize_usage_and_latency(
    records: Sequence[dict[str, float | int]],
) -> dict[str, float | int]:
    """Aggregate latency and token usage from structured usage dicts."""
    if not records:
        return {"calls": 0, "total_prompt_tokens": 0, "total_completion_tokens": 0, "avg_duration_ms": 0.0, "max_duration_ms": 0}
    durations = [int(r.get("duration_ms", 0)) for r in records]
    return {
        "calls": len(records),
        "total_prompt_tokens": sum(int(r.get("prompt_tokens", 0)) for r in records),
        "total_completion_tokens": sum(int(r.get("completion_tokens", 0)) for r in records),
        "avg_duration_ms": round(sum(durations) / len(durations), 2),
        "max_duration_ms": max(durations),
    }
