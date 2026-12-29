"""Courses, topics and enrolments: business rules and ownership checks aligned to ``01_schema.sql`` v2."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUser
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.models.content import Course, Document, Enrollment, Topic
from app.repositories import courses as repo
from app.repositories.admin_users import list_users
from app.schemas.common import Page, PageParams
from app.schemas.courses import (
    CourseCreate,
    CourseDetail,
    CourseOut,
    CourseUpdate,
    EnrollmentOut,
    EnrollRequest,
    LearnerOut,
    TopicCreate,
    TopicOut,
    TopicUpdate,
)


async def require_course(session: AsyncSession, user: CurrentUser, course_id: UUID) -> Course:
    """404 for a missing or unenrolled learner course; 403 for a non-owner trainer."""
    course = await repo.get_course(session, course_id)
    if course is None or (
        user.role == "learner" and not await repo.is_enrolled(session, course_id, user.user_id)
    ):
        raise NotFound("Course not found")
    if user.role == "trainer" and course.created_by != user.user_id:
        raise Forbidden("You do not have access to this course")
    return course


async def require_topics(session: AsyncSession, course_id: UUID, topic_ids: list[UUID]) -> None:
    """Every topic must belong to this course (stops cross-course references)."""
    known = {t.id for t in await repo.list_topics(session, course_id)}
    if not set(topic_ids) <= known:
        raise ValidationFailed("Topic does not belong to this course")


async def topic_scope(session: AsyncSession, course_id: UUID, topic_ids: list[UUID]) -> list[UUID]:
    """The chosen topics; none chosen means all material of the course.

    A document without a topic is filed under the course's own id (see SQLTopicChunkRepository).
    """
    await require_topics(session, course_id, topic_ids)
    return topic_ids or [*(t.id for t in await repo.list_topics(session, course_id)), course_id]


async def require_documents(session: AsyncSession, course_id: UUID, document_ids: list[UUID]) -> None:
    """Every chosen file must belong to this course and must have been read by the AI."""
    stmt = select(Document.id).where(Document.course_id == course_id, Document.status == "ready")
    if document_ids and not set(document_ids) <= set(await session.scalars(stmt)):
        raise ValidationFailed("A chosen file is not in this course or is not ready yet")


async def list_courses(session: AsyncSession, user: CurrentUser, p: PageParams) -> Page[CourseOut]:
    query = repo.courses_query(
        learner_id=user.user_id if user.role == "learner" else None,
        owner_id=user.user_id if user.role == "trainer" else None,
    )
    rows, total = await repo.paginate(session, query, p.offset, p.page_size)
    items = [CourseOut.model_validate(r) for r in rows]
    return Page(items=items, total=total, page=p.page, page_size=p.page_size)


async def create_course(session: AsyncSession, user: CurrentUser, body: CourseCreate) -> Course:
    course = Course(created_by=user.user_id, **body.model_dump())
    session.add(course)
    await _commit_course(session)
    return course


async def _commit_course(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if "courses_title_key" in str(exc.orig):
            raise Conflict("A course with this title already exists") from exc
        raise


async def course_detail(session: AsyncSession, user: CurrentUser, course_id: UUID) -> CourseDetail:
    course = await require_course(session, user, course_id)
    topics = [TopicOut.model_validate(t) for t in await repo.list_topics(session, course_id)]
    counts = await repo.counts(session, course_id, published_only=user.role == "learner")
    base = CourseOut.model_validate(course).model_dump()
    return CourseDetail(**base, topics=topics, topic_count=len(topics), **counts)


async def update_course(session: AsyncSession, user: CurrentUser, course_id: UUID, body: CourseUpdate) -> Course:
    course = await require_course(session, user, course_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(course, key, value)
    await _commit_course(session)
    return course


async def delete_course(session: AsyncSession, user: CurrentUser, course_id: UUID) -> list[str]:
    """Returns the stored file paths so the caller can remove them after the cascade."""
    from app.repositories.documents import storage_paths

    course = await require_course(session, user, course_id)
    paths = await storage_paths(session, course_id)
    await repo.detach_topics(session, course_id)
    await session.delete(course)
    await session.commit()
    return paths


async def list_topics(session: AsyncSession, user: CurrentUser, course_id: UUID) -> list[Topic]:
    await require_course(session, user, course_id)
    return await repo.list_topics(session, course_id)


async def create_topic(session: AsyncSession, user: CurrentUser, course_id: UUID, body: TopicCreate) -> Topic:
    await require_course(session, user, course_id)
    topics = await repo.lock_topics(session, course_id)
    topic = Topic(course_id=course_id, title=body.title)
    _place_topic(topics, topic, body.position)
    session.add(topic)
    await session.commit()
    return topic


def _place_topic(others: list[Topic], topic: Topic, position: int | None) -> None:
    """Put the topic at ``position`` (default: last) and number the list 1, 2, 3..., so two never collide."""
    index = len(others) if position is None else min(position - 1, len(others))
    for number, item in enumerate([*others[:index], topic, *others[index:]], start=1):
        item.position = number


async def _require_topic(session: AsyncSession, user: CurrentUser, topic_id: UUID) -> Topic:
    topic = await repo.get_topic(session, topic_id)
    if topic is None:
        raise NotFound("Topic not found")
    await require_course(session, user, topic.course_id)
    return topic


async def update_topic(session: AsyncSession, user: CurrentUser, topic_id: UUID, body: TopicUpdate) -> Topic:
    topic = await _require_topic(session, user, topic_id)
    if body.title is not None:
        topic.title = body.title
    if body.position is not None:
        others = [t for t in await repo.lock_topics(session, topic.course_id) if t.id != topic.id]
        _place_topic(others, topic, body.position)
    await session.commit()
    return topic


async def delete_topic(session: AsyncSession, user: CurrentUser, topic_id: UUID) -> None:
    """Keeps the topic's documents and questions; they simply no longer belong to a topic."""
    topic = await _require_topic(session, user, topic_id)
    await repo.detach_topics(session, topic.course_id, topic_id)
    await session.delete(topic)
    await session.commit()


async def list_learners(session: AsyncSession, search: str | None, p: PageParams) -> Page[LearnerOut]:
    rows, total = await list_users(
        session, offset=p.offset, limit=p.page_size, role="learner", is_active=True, search=search
    )
    items = [LearnerOut.model_validate(r) for r in rows]
    return Page(items=items, total=total, page=p.page, page_size=p.page_size)


async def list_enrollments(
    session: AsyncSession, user: CurrentUser, course_id: UUID, p: PageParams
) -> Page[EnrollmentOut]:
    await require_course(session, user, course_id)
    rows, total = await repo.paginate(session, repo.enrollments_query(course_id), p.offset, p.page_size)
    items = [EnrollmentOut.model_validate(r) for r in rows]
    return Page(items=items, total=total, page=p.page, page_size=p.page_size)


async def enroll(session: AsyncSession, user: CurrentUser, course_id: UUID, body: EnrollRequest) -> list[Enrollment]:
    """Idempotent: already-enrolled learners are skipped; only newly created rows are returned."""
    await require_course(session, user, course_id)
    wanted = None if body.all_learners else body.user_ids
    ids = await repo.learner_ids(session, wanted)
    if wanted is not None and set(wanted) - ids:
        raise ValidationFailed("Every user_id must be an active learner")
    if not ids:
        return []
    rows = [{"course_id": course_id, "user_id": uid, "enrolled_by": user.user_id} for uid in ids]
    stmt = insert(Enrollment).values(rows).on_conflict_do_nothing(index_elements=["course_id", "user_id"])
    created = list(await session.scalars(stmt.returning(Enrollment)))
    await session.commit()
    return created


async def unenroll(session: AsyncSession, user: CurrentUser, course_id: UUID, learner_id: UUID) -> None:
    await require_course(session, user, course_id)
    row = await repo.get_enrollment(session, course_id, learner_id)
    if row is None:
        raise NotFound("Enrolment not found")
    await session.delete(row)
    await session.commit()
