import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.evaluation import EvalCase, EvaluationResult, EvaluationRun


async def list_eval_cases(
    db: AsyncSession,
    course_id: uuid.UUID,
    page: int,
    page_size: int,
) -> tuple[list[EvalCase], int]:
    total = (
        await db.execute(
            select(func.count(EvalCase.id)).where(EvalCase.course_id == course_id)
        )
    ).scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        select(EvalCase)
        .where(EvalCase.course_id == course_id)
        .order_by(EvalCase.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    return list(result.scalars().all()), total


async def list_evaluation_runs(
    db: AsyncSession,
    course_id: uuid.UUID | None,
    status_filter: str | None,
    page: int,
    page_size: int,
) -> tuple[list[EvaluationRun], int]:
    filters = []
    if course_id is not None:
        filters.append(EvaluationRun.course_id == course_id)
    if status_filter is not None:
        filters.append(EvaluationRun.status == status_filter)

    count_q = select(func.count(EvaluationRun.id))
    for cond in filters:
        count_q = count_q.where(cond)
    total = (await db.execute(count_q)).scalar_one()

    offset = (page - 1) * page_size
    list_q = select(EvaluationRun)
    for cond in filters:
        list_q = list_q.where(cond)
    list_q = list_q.order_by(EvaluationRun.created_at.desc()).offset(offset).limit(page_size)
    runs = list((await db.execute(list_q)).scalars().all())
    return runs, total


async def get_evaluation_run_by_id(
    db: AsyncSession,
    run_id: uuid.UUID,
) -> EvaluationRun | None:
    result = await db.execute(select(EvaluationRun).where(EvaluationRun.id == run_id))
    return result.scalar_one_or_none()


async def list_results_for_run(
    db: AsyncSession,
    run_id: uuid.UUID,
) -> list[EvaluationResult]:
    result = await db.execute(
        select(EvaluationResult).where(EvaluationResult.run_id == run_id)
    )
    return list(result.scalars().all())
