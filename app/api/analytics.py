"""Analytics & AI usage endpoints (``/api/v1``)."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.dependencies import CurrentUser, require_role
from app.core.errors import NotFound
from app.core.rate_limit import rate_limit
from app.models.quizzes import Attempt
from app.repositories import analytics as repo
from app.repositories import courses as course_repo
from app.repositories import quizzes as quiz_repo
from app.repositories import workspace as workspace_repo
from app.services.attempts import close_expired
from app.services.courses import require_course

router = APIRouter(prefix="", tags=["analytics"])
router.dependencies.append(Depends(rate_limit()))


@router.get("/analytics/quizzes/{quiz_id}")
async def get_quiz_analytics(
    quiz_id: UUID,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    quiz = await quiz_repo.get_quiz(session, quiz_id)
    if quiz is None:
        raise NotFound("Quiz not found")
    await require_course(session, user, quiz.course_id)
    await close_expired(session, Attempt.quiz_id == quiz_id)
    return await repo.quiz_analytics(session, quiz_id)


@router.get("/analytics/courses/{course_id}/weak-topics")
async def get_weak_topics(
    course_id: UUID,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    await require_course(session, user, course_id)
    return await repo.weak_topics(session, course_id)


@router.get("/analytics/courses/{course_id}/learners/{user_id}")
async def get_learner_progress(
    course_id: UUID,
    user_id: UUID,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """One learner's attempts and topics in this course only."""
    await require_course(session, user, course_id)
    if not await course_repo.is_enrolled(session, course_id, user_id):
        raise NotFound("This learner is not enrolled in the course")
    return {
        "attempts": await workspace_repo.attempts(session, [course_id], user_id),
        "topics": await workspace_repo.topic_accuracy(session, [course_id], user_id),
    }


@router.get("/me/progress")
async def get_my_progress(
    user: CurrentUser = Depends(require_role("learner")),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    return await repo.learner_progress(session, user.user_id)


@router.get("/analytics/usage")
async def get_usage_summary(
    month: str | None = Query(None, pattern=r"^20\d\d-(0[1-9]|1[0-2])$", description="YYYY-MM; default: this month"),
    user: CurrentUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """AI tokens and cost of one month, by kind and by day (UTC)."""
    now = datetime.now(UTC)
    year, number = map(int, month.split("-")) if month else (now.year, now.month)
    start = datetime(year, number, 1, tzinfo=UTC)
    end = datetime(year + number // 12, number % 12 + 1, 1, tzinfo=UTC)
    return {"month": f"{year}-{number:02d}", **await repo.usage_summary(session, start, end)}
