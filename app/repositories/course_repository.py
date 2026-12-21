import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assignment import Assignment
from app.models.document import Document
from app.models.quiz import Quiz
from app.models.reference import Course, Enrollment, Topic, User


async def list_courses(
    db: AsyncSession,
    status_filter: str | None,
    search: str | None,
    scope_condition,
    page: int,
    page_size: int,
) -> tuple[list[Course], int]:
    filters = []
    if status_filter is not None:
        filters.append(Course.status == status_filter)
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(Course.title.ilike(pattern))
    if scope_condition is not None:
        filters.append(scope_condition)

    base_q = select(Course)
    count_q = select(func.count(Course.id))

    for cond in filters:
        base_q = base_q.where(cond)
        count_q = count_q.where(cond)

    total = (await db.execute(count_q)).scalar_one()
    offset = (page - 1) * page_size
    items = list(
        (await db.execute(base_q.order_by(Course.created_at.desc()).offset(offset).limit(page_size)))
        .scalars()
        .all()
    )
    return items, total


async def get_course_by_id(db: AsyncSession, course_id: uuid.UUID) -> Course | None:
    result = await db.execute(select(Course).where(Course.id == course_id))
    return result.scalar_one_or_none()


async def get_course_counts(db: AsyncSession, course_id: uuid.UUID) -> dict[str, int]:
    topics = (await db.execute(select(func.count(Topic.id)).where(Topic.course_id == course_id))).scalar_one()
    documents = (await db.execute(select(func.count(Document.id)).where(Document.course_id == course_id))).scalar_one()
    quizzes = (await db.execute(select(func.count(Quiz.id)).where(Quiz.course_id == course_id))).scalar_one()
    assignments = (
        await db.execute(select(func.count(Assignment.id)).where(Assignment.course_id == course_id))
    ).scalar_one()
    enrollments = (
        await db.execute(select(func.count(Enrollment.id)).where(Enrollment.course_id == course_id))
    ).scalar_one()
    return {
        "topics": int(topics),
        "documents": int(documents),
        "quizzes": int(quizzes),
        "assignments": int(assignments),
        "enrollments": int(enrollments),
    }


async def list_topics_for_course(db: AsyncSession, course_id: uuid.UUID) -> list[Topic]:
    result = await db.execute(
        select(Topic).where(Topic.course_id == course_id).order_by(Topic.position.asc())
    )
    return list(result.scalars().all())


async def get_topic_by_id(db: AsyncSession, topic_id: uuid.UUID) -> Topic | None:
    result = await db.execute(select(Topic).where(Topic.id == topic_id))
    return result.scalar_one_or_none()


async def get_next_topic_position(db: AsyncSession, course_id: uuid.UUID) -> int:
    result = await db.execute(
        select(func.coalesce(func.max(Topic.position), 0)).where(Topic.course_id == course_id)
    )
    return int(result.scalar_one()) + 1


async def list_enrollments_for_course(
    db: AsyncSession,
    course_id: uuid.UUID,
    page: int,
    page_size: int,
) -> tuple[list[tuple[Enrollment, str | None, str | None]], int]:
    total = (
        await db.execute(
            select(func.count(Enrollment.id)).where(Enrollment.course_id == course_id)
        )
    ).scalar_one()
    offset = (page - 1) * page_size
    result = await db.execute(
        select(Enrollment, User.full_name, User.email)
        .join(User, User.id == Enrollment.user_id)
        .where(Enrollment.course_id == course_id)
        .order_by(Enrollment.enrolled_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    return list(result.all()), total


async def get_enrollment(
    db: AsyncSession,
    course_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Enrollment | None:
    result = await db.execute(
        select(Enrollment).where(
            Enrollment.course_id == course_id,
            Enrollment.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()


async def list_active_learners(db: AsyncSession) -> list[User]:
    result = await db.execute(
        select(User).where(User.role == "learner", User.is_active.is_(True))
    )
    return list(result.scalars().all())


async def list_users_by_ids(db: AsyncSession, user_ids: list[uuid.UUID]) -> list[User]:
    if not user_ids:
        return []
    result = await db.execute(select(User).where(User.id.in_(user_ids)))
    return list(result.scalars().all())
