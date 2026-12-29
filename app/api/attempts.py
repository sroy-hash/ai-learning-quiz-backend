"""Attempts and marking: HTTP layer only (no database access, no business rules).

Owner: B2
Responsibility: Start, save answers, submit, automatic marking, per-learner shuffled order
Endpoints (Backend Team Guide, API specification):
  POST /quizzes/{quiz_id}/attempts (L)
  PUT /attempts/{attempt_id}/answers (L)
  POST /attempts/{attempt_id}/submit (L)
  GET /attempts/{attempt_id} (A,T,L)
  DELETE /attempts/{attempt_id} (A,T): let the learner take the quiz again
  GET /quizzes/{quiz_id}/attempts (A,T)
  GET /me/attempts (L)
"""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.dependencies import CurrentUser, get_current_user, require_role
from app.core.errors import Forbidden
from app.core.rate_limit import rate_limit
from app.schemas.attempts import AnswerSave, AttemptResult, AttemptStart, AttemptSummary
from app.schemas.common import Page, PageParams, pagination
from app.services import attempts as service

router = APIRouter(prefix="", tags=["attempts"])
router.dependencies.append(Depends(rate_limit()))


async def learner(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """Learner only. require_role is not used so the intent stays explicit: admins cannot take quizzes."""
    if user.role != "learner":
        raise Forbidden("Role is not allowed to do this")
    return user


@router.post("/quizzes/{quiz_id}/attempts", response_model=AttemptStart, status_code=201)
async def start(quiz_id: UUID, user: CurrentUser = Depends(learner), db: AsyncSession = Depends(get_session)):
    return await service.start(db, user, quiz_id)


@router.put("/attempts/{attempt_id}/answers", status_code=204)
async def save_answers(
    attempt_id: UUID, body: AnswerSave, user: CurrentUser = Depends(learner), db: AsyncSession = Depends(get_session)
):
    await service.save_answers(db, user, attempt_id, body)


@router.post("/attempts/{attempt_id}/submit", response_model=AttemptResult)
async def submit(attempt_id: UUID, user: CurrentUser = Depends(learner), db: AsyncSession = Depends(get_session)):
    return await service.submit(db, user, attempt_id)


@router.get("/attempts/{attempt_id}", response_model=AttemptResult)
async def get_attempt(
    attempt_id: UUID,
    user: CurrentUser = Depends(require_role("admin", "trainer", "learner")),
    db: AsyncSession = Depends(get_session),
):
    return await service.result(db, user, attempt_id)


@router.delete("/attempts/{attempt_id}", status_code=204)
async def allow_retake(
    attempt_id: UUID, user: CurrentUser = Depends(require_role("trainer")), db: AsyncSession = Depends(get_session)
):
    await service.allow_retake(db, user, attempt_id)


@router.get("/quizzes/{quiz_id}/attempts", response_model=Page[AttemptSummary])
async def quiz_attempts(
    quiz_id: UUID,
    p: PageParams = Depends(pagination),
    user: CurrentUser = Depends(require_role("trainer")),
    db: AsyncSession = Depends(get_session),
):
    return await service.for_quiz(db, user, quiz_id, p)


@router.get("/me/attempts", response_model=Page[AttemptSummary])
async def my_attempts(
    p: PageParams = Depends(pagination),
    user: CurrentUser = Depends(learner),
    db: AsyncSession = Depends(get_session),
):
    return await service.mine(db, user, p)
