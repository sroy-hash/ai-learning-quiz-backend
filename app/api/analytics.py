"""Analytics & AI usage endpoints (``/api/v1``)."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.dependencies import CurrentUser, require_role
from app.repositories import analytics as repo

router = APIRouter(prefix="", tags=["analytics"])


@router.get("/analytics/quizzes/{quiz_id}")
async def get_quiz_analytics(
    quiz_id: UUID,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await repo.quiz_analytics(session, quiz_id)


@router.get("/analytics/courses/{course_id}/weak-topics")
async def get_weak_topics(
    course_id: UUID,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    return await repo.weak_topics(session, course_id)


@router.get("/me/progress")
async def get_my_progress(
    user: CurrentUser = Depends(require_role("learner")),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    return await repo.learner_progress(session, user.user_id)


@router.get("/analytics/usage")
async def get_usage_summary(
    user: CurrentUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    return await repo.usage_summary(session)
