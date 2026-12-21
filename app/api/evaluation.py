import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, require_admin, require_staff
from app.db.dependencies import get_db
from app.schemas.common import Page
from app.schemas.evaluation import (
    EvalCaseCreate,
    EvalCaseOut,
    EvaluationRunDetail,
    EvaluationRunOut,
    EvaluationRunRequest,
)
from app.schemas.job import JobOut
from app.services import evaluation_service


router = APIRouter(tags=["Evaluation"])


@router.get("/courses/{course_id}/eval-cases", response_model=Page[EvalCaseOut])
async def list_eval_cases(
    course_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await evaluation_service.get_course_eval_cases(db, course_id, page, page_size, _current_user)


@router.post(
    "/courses/{course_id}/eval-cases",
    response_model=EvalCaseOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_eval_case(
    course_id: uuid.UUID,
    data: EvalCaseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    return await evaluation_service.create_eval_case(db, course_id, data, current_user)


@router.post(
    "/courses/{course_id}/evaluations",
    response_model=JobOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def trigger_evaluation_run(
    course_id: uuid.UUID,
    data: EvaluationRunRequest,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_admin),
):
    return await evaluation_service.start_evaluation_run(db, course_id, data, current_user)


@router.get("/evaluations", response_model=Page[EvaluationRunOut])
async def list_evaluations(
    course_id: uuid.UUID | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_admin),
):
    return await evaluation_service.get_evaluations(
        db, course_id, status_filter, page, page_size
    )


@router.get("/evaluations/{run_id}", response_model=EvaluationRunDetail)
async def get_evaluation_detail(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_admin),
):
    return await evaluation_service.get_evaluation_detail(db, run_id)
