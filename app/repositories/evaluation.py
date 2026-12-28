"""Evaluation cases, runs, and per-case results repository (``01_schema.sql`` v2)."""

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform import EvalCase, EvaluationResult, EvaluationRun


async def create_eval_case(
    session: AsyncSession,
    *,
    course_id: UUID,
    question: str,
    reference_answer: str,
    reference_context: str | None = None,
    created_by: UUID | None = None,
) -> EvalCase:
    case = EvalCase(
        course_id=course_id,
        question=question,
        reference_answer=reference_answer,
        reference_context=reference_context,
        created_by=created_by,
    )
    session.add(case)
    await session.flush()
    await session.refresh(case)
    return case


async def list_eval_cases(session: AsyncSession, course_id: UUID) -> list[EvalCase]:
    stmt = select(EvalCase).where(EvalCase.course_id == course_id).order_by(EvalCase.created_at.asc())
    return list((await session.execute(stmt)).scalars().all())


async def create_evaluation_run(
    session: AsyncSession,
    *,
    course_id: UUID | None,
    job_id: UUID | None = None,
    config: dict[str, Any] | None = None,
    created_by: UUID | None = None,
) -> EvaluationRun:
    run = EvaluationRun(
        course_id=course_id,
        job_id=job_id,
        status="queued",
        config=config,
        created_by=created_by,
    )
    session.add(run)
    await session.flush()
    await session.refresh(run)
    return run


async def list_evaluation_runs(
    session: AsyncSession,
    *,
    course_id: UUID | None = None,
) -> list[EvaluationRun]:
    stmt = select(EvaluationRun)
    if course_id is not None:
        stmt = stmt.where(EvaluationRun.course_id == course_id)
    return list((await session.execute(stmt.order_by(EvaluationRun.created_at.desc()))).scalars().all())


async def get_evaluation_run(session: AsyncSession, run_id: UUID) -> EvaluationRun | None:
    return await session.get(EvaluationRun, run_id)


async def list_evaluation_results(session: AsyncSession, run_id: UUID) -> list[EvaluationResult]:
    stmt = (
        select(EvaluationResult)
        .join(EvalCase, EvalCase.id == EvaluationResult.case_id)
        .where(EvaluationResult.run_id == run_id)
        .order_by(EvalCase.created_at.asc())
    )
    return list((await session.execute(stmt)).scalars().all())


async def save_evaluation_result(
    session: AsyncSession,
    *,
    run_id: UUID,
    case_id: UUID,
    answer: str | None = None,
    contexts: list[str] | None = None,
    metrics: dict[str, Any] | None = None,
    error: str | None = None,
) -> EvaluationResult:
    row = EvaluationResult(
        run_id=run_id,
        case_id=case_id,
        answer=answer,
        contexts=contexts,
        metrics=metrics,
        error=error,
    )
    session.add(row)
    await session.flush()
    return row
