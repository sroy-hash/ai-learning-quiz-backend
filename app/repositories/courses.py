"""Courses, topics and enrolments: database queries. Owner: B2.

Every query on a tenant table takes org_id as a required argument.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.accounts import Membership
from app.models.content import Course, Document, Enrollment, Topic
from app.models.quizzes import Quiz


async def paginate(session: AsyncSession, stmt: Select, offset: int, limit: int) -> tuple[list[Any], int]:
    """Shared by the B2 repositories: one page of ORM rows plus the total."""
    total = await session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = await session.scalars(stmt.offset(offset).limit(limit))
    return list(rows), total or 0


def courses_query(org_id: UUID, learner_id: UUID | None) -> Select:
    stmt = select(Course).where(Course.org_id == org_id).order_by(Course.created_at.desc(), Course.id)
    if learner_id:
        stmt = stmt.join(Enrollment, Enrollment.course_id == Course.id).where(
            Enrollment.org_id == org_id, Enrollment.user_id == learner_id
        )
    return stmt


async def get_course(session: AsyncSession, org_id: UUID, course_id: UUID) -> Course | None:
    return await session.scalar(select(Course).where(Course.org_id == org_id, Course.id == course_id))


async def is_enrolled(session: AsyncSession, org_id: UUID, course_id: UUID, user_id: UUID) -> bool:
    stmt = select(Enrollment.id).where(
        Enrollment.org_id == org_id, Enrollment.course_id == course_id, Enrollment.user_id == user_id
    )
    return await session.scalar(stmt) is not None


async def counts(session: AsyncSession, org_id: UUID, course_id: UUID, published_only: bool) -> dict[str, int]:
    result = {}
    for name, model in (("document_count", Document), ("quiz_count", Quiz), ("enrollment_count", Enrollment)):
        stmt = select(func.count(model.id)).where(model.org_id == org_id, model.course_id == course_id)
        if published_only and model is Quiz:
            stmt = stmt.where(Quiz.status == "published")
        result[name] = await session.scalar(stmt) or 0
    return result


async def list_topics(session: AsyncSession, org_id: UUID, course_id: UUID) -> list[Topic]:
    stmt = select(Topic).where(Topic.org_id == org_id, Topic.course_id == course_id)
    return list(await session.scalars(stmt.order_by(Topic.position, Topic.created_at)))


async def get_topic(session: AsyncSession, org_id: UUID, topic_id: UUID) -> Topic | None:
    return await session.scalar(select(Topic).where(Topic.org_id == org_id, Topic.id == topic_id))


async def next_topic_position(session: AsyncSession, org_id: UUID, course_id: UUID) -> int:
    stmt = select(func.coalesce(func.max(Topic.position), 0))
    stmt = stmt.where(Topic.org_id == org_id, Topic.course_id == course_id)
    return (await session.scalar(stmt) or 0) + 1


def enrollments_query(org_id: UUID, course_id: UUID) -> Select:
    stmt = select(Enrollment).where(Enrollment.org_id == org_id, Enrollment.course_id == course_id)
    return stmt.order_by(Enrollment.enrolled_at, Enrollment.id)


async def get_enrollment(session: AsyncSession, org_id: UUID, course_id: UUID, user_id: UUID) -> Enrollment | None:
    return await session.scalar(enrollments_query(org_id, course_id).where(Enrollment.user_id == user_id))


async def learner_ids(session: AsyncSession, org_id: UUID, only: list[UUID] | None = None) -> set[UUID]:
    stmt = select(Membership.user_id).where(Membership.org_id == org_id, Membership.role == "learner")
    if only is not None:
        stmt = stmt.where(Membership.user_id.in_(only))
    return set(await session.scalars(stmt))
