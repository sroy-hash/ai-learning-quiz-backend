import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, require_admin, require_learner, require_staff
from app.db.dependencies import get_db
from app.schemas.analytics import (
    CourseWeakTopicsOut,
    LearnerProgressOut,
    QuizAnalyticsOut,
    UsageAnalyticsOut,
)
from app.services import analytics_service


router = APIRouter(tags=["Analytics"])


@router.get("/analytics/quizzes/{quiz_id}", response_model=QuizAnalyticsOut)
async def get_quiz_analytics(
    quiz_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await analytics_service.get_quiz_analytics(db, quiz_id, _current_user)


@router.get(
    "/analytics/courses/{course_id}/weak-topics",
    response_model=CourseWeakTopicsOut,
)
async def get_course_weak_topics(
    course_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await analytics_service.get_course_weak_topics(db, course_id, _current_user)


@router.get("/me/progress", response_model=LearnerProgressOut)
async def get_my_progress(
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_learner),
):
    return await analytics_service.get_learner_progress(db, current_user)


@router.get("/analytics/usage", response_model=UsageAnalyticsOut)
async def get_usage_analytics(
    month: str | None = Query(default=None, description="Optional month filter YYYY-MM"),
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_admin),
):
    return await analytics_service.get_usage_analytics(db, month)
