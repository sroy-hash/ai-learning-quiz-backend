"""Courses, topics and enrolments: database queries aligned to ``01_schema.sql`` v2."""

from typing import Any
from uuid import UUID

from sqlalchemy import Select, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.accounts import User
from app.models.content import Course, Document, Enrollment, Topic
from app.models.quizzes import Question, Quiz


async def paginate(session: AsyncSession, stmt: Select, offset: int, limit: int) -> tuple[list[Any], int]:
    """Return one page of ORM rows plus the total count."""
    total = await session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = await session.scalars(stmt.offset(offset).limit(limit))
    return list(rows), total or 0


def courses_query(learner_id: UUID | None = None, owner_id: UUID | None = None) -> Select:
    stmt = select(Course).order_by(Course.created_at.desc(), Course.id)
    if learner_id:
        stmt = stmt.join(Enrollment, Enrollment.course_id == Course.id).where(Enrollment.user_id == learner_id)
    if owner_id:
        stmt = stmt.where(Course.created_by == owner_id)
    return stmt


async def get_course(session: AsyncSession, course_id: UUID) -> Course | None:
    return await session.scalar(select(Course).where(Course.id == course_id))


async def is_enrolled(session: AsyncSession, course_id: UUID, user_id: UUID) -> bool:
    stmt = select(Enrollment.id).where(Enrollment.course_id == course_id, Enrollment.user_id == user_id)
    return await session.scalar(stmt) is not None


async def counts(session: AsyncSession, course_id: UUID, published_only: bool) -> dict[str, int]:
    result = {}
    for name, model in (("document_count", Document), ("quiz_count", Quiz), ("enrollment_count", Enrollment)):
        stmt = select(func.count(model.id)).where(model.course_id == course_id)
        if published_only and model is Quiz:
            stmt = stmt.where(Quiz.status == "published")
        result[name] = await session.scalar(stmt) or 0
    return result


async def list_topics(session: AsyncSession, course_id: UUID) -> list[Topic]:
    stmt = select(Topic).where(Topic.course_id == course_id)
    return list(await session.scalars(stmt.order_by(Topic.position, Topic.created_at)))


async def get_topic(session: AsyncSession, topic_id: UUID) -> Topic | None:
    return await session.scalar(select(Topic).where(Topic.id == topic_id))


async def detach_topics(session: AsyncSession, course_id: UUID, topic_id: UUID | None = None) -> None:
    """Clear topic links first: their foreign keys block deleting the topic or its course."""
    for model in (Question, Document):
        stmt = update(model).where(model.course_id == course_id, model.topic_id.is_not(None))
        if topic_id is not None:
            stmt = stmt.where(model.topic_id == topic_id)
        await session.execute(stmt.values(topic_id=None))


async def lock_topics(session: AsyncSession, course_id: UUID) -> list[Topic]:
    """The course's topics in order. Locks the course, so two people reordering at once wait for each other."""
    await session.execute(select(Course.id).where(Course.id == course_id).with_for_update())
    stmt = select(Topic).where(Topic.course_id == course_id).order_by(Topic.position, Topic.created_at)
    return list(await session.scalars(stmt.execution_options(populate_existing=True)))


def enrollments_query(course_id: UUID) -> Select:
    return select(Enrollment).where(Enrollment.course_id == course_id).order_by(Enrollment.enrolled_at, Enrollment.id)


async def get_enrollment(session: AsyncSession, course_id: UUID, user_id: UUID) -> Enrollment | None:
    return await session.scalar(enrollments_query(course_id).where(Enrollment.user_id == user_id))


async def learner_ids(session: AsyncSession, only: list[UUID] | None = None) -> set[UUID]:
    stmt = select(User.id).where(User.role == "learner", User.is_active.is_(True))
    if only is not None:
        stmt = stmt.where(User.id.in_(only))
    return set(await session.scalars(stmt))
