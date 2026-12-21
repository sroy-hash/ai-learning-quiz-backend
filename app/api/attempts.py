import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, require_any_role, require_learner, require_staff
from app.db.dependencies import get_db
from app.schemas.attempt import AnswerSave, AttemptResult, AttemptStart, AttemptSummary
from app.schemas.common import Page
from app.services import attempt_service


router = APIRouter(tags=["Attempts"])


@router.post(
    "/quizzes/{quiz_id}/attempts",
    response_model=AttemptStart,
    status_code=status.HTTP_201_CREATED,
)
async def start_attempt(
    quiz_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_learner),
):
    return await attempt_service.start_attempt(db, quiz_id, current_user)


@router.put(
    "/attempts/{attempt_id}/answers",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def save_answers(
    attempt_id: uuid.UUID,
    data: AnswerSave,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_learner),
):
    await attempt_service.save_answers(db, attempt_id, data, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/attempts/{attempt_id}/submit", response_model=AttemptResult)
async def submit_attempt(
    attempt_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_learner),
):
    return await attempt_service.submit_attempt(db, attempt_id, current_user)


@router.get("/attempts/{attempt_id}", response_model=AttemptResult)
async def get_attempt(
    attempt_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    return await attempt_service.get_attempt_detail(db, attempt_id, current_user)


@router.get("/quizzes/{quiz_id}/attempts", response_model=Page[AttemptSummary])
async def list_quiz_attempts(
    quiz_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await attempt_service.get_quiz_attempt_summaries(db, quiz_id, page, page_size, _current_user)


@router.get("/me/attempts", response_model=Page[AttemptSummary])
async def list_my_attempts(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_learner),
):
    return await attempt_service.get_my_attempt_summaries(db, current_user, page, page_size)
