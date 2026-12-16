"""Courses, topics and enrolments: business rules and ownership checks. Owner: B2.

Calls repositories; never writes SQL. Tenant methods receive org_id from the token.
"""

from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUser
from app.core.errors import NotFound, ValidationFailed
from app.models.content import Course, Enrollment, Topic
from app.repositories import courses as repo
from app.schemas.common import Page, PageParams
from app.schemas.courses import (
    CourseCreate,
    CourseDetail,
    CourseOut,
    CourseUpdate,
    EnrollmentOut,
    EnrollRequest,
    TopicCreate,
    TopicOut,
    TopicUpdate,
)


async def require_course(session: AsyncSession, user: CurrentUser, course_id: UUID) -> Course:
    """404 for another organisation's course, or one a learner is not enrolled in."""
    course = await repo.get_course(session, user.org_id, course_id)
    if course is None or (
        user.role == "learner" and not await repo.is_enrolled(session, user.org_id, course_id, user.user_id)
    ):
        raise NotFound("Course not found")
    return course


async def require_topics(session: AsyncSession, org_id: UUID, course_id: UUID, topic_ids: list[UUID]) -> None:
    """Every topic must belong to this course (stops cross-course and cross-organisation references)."""
    known = {t.id for t in await repo.list_topics(session, org_id, course_id)}
    if not set(topic_ids) <= known:
        raise ValidationFailed("Topic does not belong to this course")


async def list_courses(session: AsyncSession, user: CurrentUser, p: PageParams) -> Page[CourseOut]:
    learner = user.user_id if user.role == "learner" else None
    rows, total = await repo.paginate(session, repo.courses_query(user.org_id, learner), p.offset, p.page_size)
    items = [CourseOut.model_validate(r) for r in rows]
    return Page(items=items, total=total, page=p.page, page_size=p.page_size)


async def create_course(session: AsyncSession, user: CurrentUser, body: CourseCreate) -> Course:
    course = Course(org_id=user.org_id, created_by=user.user_id, **body.model_dump())
    session.add(course)
    await session.commit()
    return course


async def course_detail(session: AsyncSession, user: CurrentUser, course_id: UUID) -> CourseDetail:
    course = await require_course(session, user, course_id)
    topics = [TopicOut.model_validate(t) for t in await repo.list_topics(session, user.org_id, course_id)]
    counts = await repo.counts(session, user.org_id, course_id, published_only=user.role == "learner")
    base = CourseOut.model_validate(course).model_dump()
    return CourseDetail(**base, topics=topics, topic_count=len(topics), **counts)


async def update_course(session: AsyncSession, user: CurrentUser, course_id: UUID, body: CourseUpdate) -> Course:
    course = await require_course(session, user, course_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(course, key, value)
    await session.commit()
    return course


async def delete_course(session: AsyncSession, user: CurrentUser, course_id: UUID) -> list[str]:
    """Returns the stored file paths so the caller can remove them after the cascade."""
    from app.repositories.documents import storage_paths

    course = await require_course(session, user, course_id)
    paths = await storage_paths(session, user.org_id, course_id)
    await session.delete(course)
    await session.commit()
    return paths


async def list_topics(session: AsyncSession, user: CurrentUser, course_id: UUID) -> list[Topic]:
    await require_course(session, user, course_id)
    return await repo.list_topics(session, user.org_id, course_id)


async def create_topic(session: AsyncSession, user: CurrentUser, course_id: UUID, body: TopicCreate) -> Topic:
    await require_course(session, user, course_id)
    position = body.position or await repo.next_topic_position(session, user.org_id, course_id)
    topic = Topic(org_id=user.org_id, course_id=course_id, title=body.title, position=position)
    session.add(topic)
    await session.commit()
    return topic


async def _require_topic(session: AsyncSession, user: CurrentUser, topic_id: UUID) -> Topic:
    topic = await repo.get_topic(session, user.org_id, topic_id)
    if topic is None:
        raise NotFound("Topic not found")
    return topic


async def update_topic(session: AsyncSession, user: CurrentUser, topic_id: UUID, body: TopicUpdate) -> Topic:
    topic = await _require_topic(session, user, topic_id)
    for key, value in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(topic, key, value)
    await session.commit()
    return topic


async def delete_topic(session: AsyncSession, user: CurrentUser, topic_id: UUID) -> None:
    await session.delete(await _require_topic(session, user, topic_id))
    await session.commit()


async def list_enrollments(
    session: AsyncSession, user: CurrentUser, course_id: UUID, p: PageParams
) -> Page[EnrollmentOut]:
    await require_course(session, user, course_id)
    rows, total = await repo.paginate(session, repo.enrollments_query(user.org_id, course_id), p.offset, p.page_size)
    items = [EnrollmentOut.model_validate(r) for r in rows]
    return Page(items=items, total=total, page=p.page, page_size=p.page_size)


async def enroll(session: AsyncSession, user: CurrentUser, course_id: UUID, body: EnrollRequest) -> list[Enrollment]:
    """Idempotent: already-enrolled learners are skipped; only newly created rows are returned."""
    await require_course(session, user, course_id)
    wanted = None if body.all_learners else body.user_ids
    ids = await repo.learner_ids(session, user.org_id, wanted)
    if wanted is not None and set(wanted) - ids:
        raise ValidationFailed("Every user_id must be a learner in your organisation")
    if not ids:
        return []
    rows = [{"org_id": user.org_id, "course_id": course_id, "user_id": uid} for uid in ids]
    stmt = insert(Enrollment).values(rows).on_conflict_do_nothing(index_elements=["course_id", "user_id"])
    created = list(await session.scalars(stmt.returning(Enrollment)))
    await session.commit()
    return created


async def unenroll(session: AsyncSession, user: CurrentUser, course_id: UUID, learner_id: UUID) -> None:
    await require_course(session, user, course_id)
    row = await repo.get_enrollment(session, user.org_id, course_id, learner_id)
    if row is None:
        raise NotFound("Enrolment not found")
    await session.delete(row)
    await session.commit()
