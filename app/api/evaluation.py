"""Evaluation cases and run endpoints (``/api/v1``)."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.dependencies import CurrentUser, require_role
from app.core.errors import NotFound
from app.core.rate_limit import rate_limit
from app.models.platform import EvalCase
from app.repositories import evaluation as repo
from app.repositories import jobs as job_repo
from app.services.courses import require_course

router = APIRouter(prefix="", tags=["evaluation"])
router.dependencies.append(Depends(rate_limit()))


class EvalCaseCreate(BaseModel):
    question: str = Field(min_length=1)
    reference_answer: str = Field(min_length=1)
    reference_context: str | None = None


async def _own_case(session: AsyncSession, user: CurrentUser, case_id: UUID) -> EvalCase:
    case = await session.get(EvalCase, case_id)
    if case is None:
        raise NotFound("Test question not found")
    await require_course(session, user, case.course_id)
    return case


class EvaluationConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    scores: bool = Field(False, description="Also let the judge model give the four RAGAS scores")
    max_cases: int | None = Field(None, ge=1, description="Use only the first questions")


class EvaluationRunRequest(BaseModel):
    config: EvaluationConfig = Field(default_factory=EvaluationConfig)


@router.get("/courses/{course_id}/eval-cases")
async def list_eval_cases(
    course_id: UUID,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    await require_course(session, user, course_id)
    rows = await repo.list_eval_cases(session, course_id)
    return [
        {
            "id": str(r.id),
            "course_id": str(r.course_id),
            "question": r.question,
            "reference_answer": r.reference_answer,
            "reference_context": r.reference_context,
        }
        for r in rows
    ]


@router.post("/courses/{course_id}/eval-cases", status_code=status.HTTP_201_CREATED)
async def create_eval_case(
    course_id: UUID,
    body: EvalCaseCreate,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await require_course(session, user, course_id)
    row = await repo.create_eval_case(
        session,
        course_id=course_id,
        question=body.question,
        reference_answer=body.reference_answer,
        reference_context=body.reference_context,
        created_by=user.user_id,
    )
    await session.commit()
    return {"id": str(row.id), "course_id": str(row.course_id), "question": row.question}


@router.put("/eval-cases/{case_id}")
async def update_eval_case(
    case_id: UUID,
    body: EvalCaseCreate,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    case = await _own_case(session, user, case_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(case, key, value)
    await session.commit()
    return {"id": str(case.id), "question": case.question, "reference_answer": case.reference_answer}


@router.delete("/eval-cases/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_eval_case(
    case_id: UUID,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> None:
    """Also removes its answers in earlier runs; the totals of those runs stay."""
    await session.delete(await _own_case(session, user, case_id))
    await session.commit()


@router.post(
    "/courses/{course_id}/evaluations",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("ai"))],
)
async def trigger_evaluation_run(
    course_id: UUID,
    body: EvaluationRunRequest = EvaluationRunRequest(),
    user: CurrentUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await require_course(session, user, course_id)
    job = await job_repo.enqueue_job(
        session,
        job_type="evaluation",
        course_id=course_id,
        created_by=user.user_id,
        payload={"course_id": str(course_id), "config": body.config.model_dump(exclude_defaults=True)},
    )
    run = await repo.create_evaluation_run(
        session,
        course_id=course_id,
        job_id=job.id,
        config=body.config.model_dump(exclude_defaults=True),
        created_by=user.user_id,
    )
    await session.commit()
    return {"job_id": str(job.id), "evaluation_run_id": str(run.id), "status": run.status}


@router.get("/evaluations")
async def list_evaluation_runs(
    course_id: UUID | None = None,
    user: CurrentUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    rows = await repo.list_evaluation_runs(session, course_id=course_id)
    return [
        {
            "id": str(r.id),
            "course_id": str(r.course_id) if r.course_id else None,
            "job_id": str(r.job_id) if r.job_id else None,
            "status": r.status,
            "config": r.config,
            "metrics": r.metrics,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get("/evaluations/{run_id}")
async def get_evaluation_run(
    run_id: UUID,
    user: CurrentUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    run = await repo.get_evaluation_run(session, run_id)
    if run is None:
        raise NotFound("Evaluation run not found")
    results = await repo.list_evaluation_results(session, run_id)
    return {
        "id": str(run.id),
        "course_id": str(run.course_id) if run.course_id else None,
        "job_id": str(run.job_id) if run.job_id else None,
        "status": run.status,
        "config": run.config,
        "metrics": run.metrics,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "results": [
            {
                "case_id": str(res.case_id),
                "answer": res.answer,
                "contexts": res.contexts,
                "metrics": res.metrics,
                "error": res.error,
            }
            for res in results
        ],
    }
