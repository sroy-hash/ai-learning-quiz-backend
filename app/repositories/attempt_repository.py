import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attempt import Attempt, AttemptAnswer
from app.models.quiz import Quiz
from app.models.reference import Enrollment, User


async def is_user_enrolled(
    db: AsyncSession,
    course_id: uuid.UUID,
    user_id: uuid.UUID,
) -> bool:
    result = await db.execute(
        select(Enrollment.id).where(
            Enrollment.course_id == course_id,
            Enrollment.user_id == user_id,
        )
    )
    return result.scalar_one_or_none() is not None


async def get_attempt_by_id(db: AsyncSession, attempt_id: uuid.UUID) -> Attempt | None:
    result = await db.execute(select(Attempt).where(Attempt.id == attempt_id))
    return result.scalar_one_or_none()


async def get_existing_attempt(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Attempt | None:
    result = await db.execute(
        select(Attempt).where(Attempt.quiz_id == quiz_id, Attempt.user_id == user_id)
    )
    return result.scalar_one_or_none()


async def get_attempt_answers(
    db: AsyncSession,
    attempt_id: uuid.UUID,
) -> list[AttemptAnswer]:
    result = await db.execute(
        select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt_id)
    )
    return list(result.scalars().all())


async def list_quiz_attempts(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    page: int,
    page_size: int,
) -> tuple[list[tuple[Attempt, str | None, str | None]], int]:
    total = (
        await db.execute(select(func.count(Attempt.id)).where(Attempt.quiz_id == quiz_id))
    ).scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        select(Attempt, Quiz.title, User.full_name)
        .join(Quiz, Quiz.id == Attempt.quiz_id)
        .join(User, User.id == Attempt.user_id)
        .where(Attempt.quiz_id == quiz_id)
        .order_by(Attempt.started_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    return list(result.all()), total


async def list_user_attempts(
    db: AsyncSession,
    user_id: uuid.UUID,
    page: int,
    page_size: int,
) -> tuple[list[tuple[Attempt, str | None, str | None]], int]:
    total = (
        await db.execute(select(func.count(Attempt.id)).where(Attempt.user_id == user_id))
    ).scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        select(Attempt, Quiz.title, User.full_name)
        .join(Quiz, Quiz.id == Attempt.quiz_id)
        .join(User, User.id == Attempt.user_id)
        .where(Attempt.user_id == user_id)
        .order_by(Attempt.started_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    return list(result.all()), total
