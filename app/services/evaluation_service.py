import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser
from app.core.errors import bad_request, not_found
from app.core.rbac import ensure_course_access
from app.models.evaluation import EvalCase, EvaluationRun
from app.models.job import AIJob
from app.repositories.evaluation_repository import (
    get_evaluation_run_by_id,
    list_eval_cases,
    list_evaluation_runs,
    list_results_for_run,
)
from app.repositories.quiz_repository import course_exists
from app.schemas.common import Page
from app.schemas.evaluation import (
    EvalCaseCreate,
    EvalCaseOut,
    EvaluationResultOut,
    EvaluationRunDetail,
    EvaluationRunOut,
    EvaluationRunRequest,
)
from app.services.job_service import enqueue_job


VALID_RUN_STATUSES = ("queued", "running", "completed", "failed")


async def get_course_eval_cases(
    db: AsyncSession,
    course_id: uuid.UUID,
    page: int,
    page_size: int,
    current_user: CurrentUser | None = None,
) -> Page[EvalCaseOut]:
    if current_user is not None:
        await ensure_course_access(db, course_id, current_user)
    elif not await course_exists(db, course_id):
        raise not_found("Course not found.")

    rows, total = await list_eval_cases(db, course_id, page, page_size)
    return Page(
        items=[EvalCaseOut.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


async def create_eval_case(
    db: AsyncSession,
    course_id: uuid.UUID,
    data: EvalCaseCreate,
    current_user: CurrentUser,
) -> EvalCase:
    await ensure_course_access(db, course_id, current_user)

    row = EvalCase(
        course_id=course_id,
        question=data.question.strip(),
        reference_answer=data.reference_answer.strip(),
        reference_context=data.reference_context.strip() if data.reference_context else None,
        created_by=current_user.id,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def start_evaluation_run(
    db: AsyncSession,
    course_id: uuid.UUID,
    data: EvaluationRunRequest,
    current_user: CurrentUser,
) -> AIJob:
    if not await course_exists(db, course_id):
        raise not_found("Course not found.")

    eval_run = EvaluationRun(
        course_id=course_id,
        status="queued",
        config=data.config,
        created_by=current_user.id,
    )
    db.add(eval_run)
    await db.flush()

    job = await enqueue_job(
        db=db,
        job_type="evaluation",
        payload={
            "evaluation_run_id": str(eval_run.id),
            "course_id": str(course_id),
            "config": data.config,
        },
        course_id=course_id,
        created_by=current_user.id,
        commit=False,
    )

    eval_run.job_id = job.id
    await db.commit()
    await db.refresh(job)
    return job


async def get_evaluations(
    db: AsyncSession,
    course_id: uuid.UUID | None,
    status_filter: str | None,
    page: int,
    page_size: int,
) -> Page[EvaluationRunOut]:
    if status_filter is not None and status_filter not in VALID_RUN_STATUSES:
        raise bad_request(
            f"Invalid status filter. Allowed: {', '.join(VALID_RUN_STATUSES)}."
        )

    rows, total = await list_evaluation_runs(
        db, course_id, status_filter, page, page_size
    )
    return Page(
        items=[EvaluationRunOut.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


async def get_evaluation_detail(
    db: AsyncSession,
    run_id: uuid.UUID,
) -> EvaluationRunDetail:
    eval_run = await get_evaluation_run_by_id(db, run_id)
    if eval_run is None:
        raise not_found("Evaluation run not found.")

    results = await list_results_for_run(db, run_id)
    return EvaluationRunDetail(
        id=eval_run.id,
        course_id=eval_run.course_id,
        job_id=eval_run.job_id,
        status=eval_run.status,
        config=eval_run.config,
        metrics=eval_run.metrics,
        created_by=eval_run.created_by,
        created_at=eval_run.created_at,
        finished_at=eval_run.finished_at,
        results=[EvaluationResultOut.model_validate(r) for r in results],
    )
