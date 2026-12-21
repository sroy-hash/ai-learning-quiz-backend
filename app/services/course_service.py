import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser
from app.core.errors import bad_request, conflict, not_found
from app.core.rbac import build_course_scope_condition, ensure_course_access
from app.models.reference import Course, Enrollment, Topic
from app.repositories.course_repository import (
    get_course_by_id,
    get_course_counts,
    get_enrollment,
    get_next_topic_position,
    get_topic_by_id,
    list_active_learners,
    list_courses,
    list_enrollments_for_course,
    list_topics_for_course,
    list_users_by_ids,
)
from app.schemas.common import Page
from app.schemas.course import (
    CourseCounts,
    CourseCreate,
    CourseDetail,
    CourseOut,
    CourseUpdate,
    EnrollRequest,
    EnrollmentOut,
    TopicCreate,
    TopicOut,
    TopicUpdate,
)


VALID_COURSE_STATUSES = ("active", "archived")


async def get_courses(
    db: AsyncSession,
    status_filter: str | None,
    search: str | None,
    page: int,
    page_size: int,
    current_user: CurrentUser,
) -> Page[CourseOut]:
    if status_filter is not None and status_filter not in VALID_COURSE_STATUSES:
        raise bad_request(
            f"Invalid status filter. Allowed: {', '.join(VALID_COURSE_STATUSES)}."
        )

    # Admins/super_admins see all; trainers see owned/enrolled; learners see enrolled
    scope_cond = build_course_scope_condition(current_user)
    rows, total = await list_courses(
        db=db,
        status_filter=status_filter,
        search=search,
        scope_condition=scope_cond,
        page=page,
        page_size=page_size,
    )
    return Page(
        items=[CourseOut.model_validate(c) for c in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


async def create_course(
    db: AsyncSession,
    data: CourseCreate,
    current_user: CurrentUser,
) -> Course:
    course = Course(
        title=data.title.strip(),
        description=data.description,
        status="active",
        created_by=current_user.id,
    )
    db.add(course)
    await db.commit()
    await db.refresh(course)
    return course


async def get_course_detail(
    db: AsyncSession,
    course_id: uuid.UUID,
    current_user: CurrentUser,
) -> CourseDetail:
    await ensure_course_access(db, course_id, current_user)
    course = await get_course_by_id(db, course_id)
    if course is None:
        raise not_found("Course not found.")

    topics = await list_topics_for_course(db, course_id)
    counts = await get_course_counts(db, course_id)
    return CourseDetail(
        id=course.id,
        title=course.title,
        description=course.description,
        status=course.status,
        created_by=course.created_by,
        created_at=course.created_at,
        updated_at=course.updated_at,
        topics=[TopicOut.model_validate(t) for t in topics],
        counts=CourseCounts(**counts),
    )


async def update_course(
    db: AsyncSession,
    course_id: uuid.UUID,
    data: CourseUpdate,
    current_user: CurrentUser,
) -> Course:
    await ensure_course_access(db, course_id, current_user)
    course = await get_course_by_id(db, course_id)
    if course is None:
        raise not_found("Course not found.")

    updates = data.model_dump(exclude_unset=True)
    if "title" in updates:
        if not updates["title"] or not updates["title"].strip():
            raise bad_request("Course title cannot be blank.")
        course.title = updates["title"].strip()
    if "description" in updates:
        course.description = updates["description"]
    if "status" in updates and updates["status"] is not None:
        course.status = updates["status"]

    await db.commit()
    await db.refresh(course)
    return course


async def delete_course(
    db: AsyncSession,
    course_id: uuid.UUID,
    current_user: CurrentUser,
) -> None:
    await ensure_course_access(db, course_id, current_user)
    course = await get_course_by_id(db, course_id)
    if course is None:
        raise not_found("Course not found.")
    await db.delete(course)
    await db.commit()


async def get_course_topics(
    db: AsyncSession,
    course_id: uuid.UUID,
    current_user: CurrentUser,
) -> list[TopicOut]:
    await ensure_course_access(db, course_id, current_user)
    topics = await list_topics_for_course(db, course_id)
    return [TopicOut.model_validate(t) for t in topics]


async def create_topic(
    db: AsyncSession,
    course_id: uuid.UUID,
    data: TopicCreate,
    current_user: CurrentUser,
) -> Topic:
    await ensure_course_access(db, course_id, current_user)
    position = (
        data.position
        if data.position is not None
        else await get_next_topic_position(db, course_id)
    )
    topic = Topic(
        course_id=course_id,
        title=data.title.strip(),
        position=position,
    )
    db.add(topic)
    await db.commit()
    await db.refresh(topic)
    return topic


async def update_topic(
    db: AsyncSession,
    topic_id: uuid.UUID,
    data: TopicUpdate,
    current_user: CurrentUser,
) -> Topic:
    topic = await get_topic_by_id(db, topic_id)
    if topic is None:
        raise not_found("Topic not found.")
    await ensure_course_access(db, topic.course_id, current_user, message="Topic not found.")

    updates = data.model_dump(exclude_unset=True)
    if "title" in updates:
        if not updates["title"] or not updates["title"].strip():
            raise bad_request("Topic title cannot be blank.")
        topic.title = updates["title"].strip()
    if "position" in updates and updates["position"] is not None:
        topic.position = updates["position"]

    await db.commit()
    await db.refresh(topic)
    return topic


async def delete_topic(
    db: AsyncSession,
    topic_id: uuid.UUID,
    current_user: CurrentUser,
) -> None:
    topic = await get_topic_by_id(db, topic_id)
    if topic is None:
        raise not_found("Topic not found.")
    await ensure_course_access(db, topic.course_id, current_user, message="Topic not found.")
    await db.delete(topic)
    await db.commit()


async def get_course_enrollments(
    db: AsyncSession,
    course_id: uuid.UUID,
    page: int,
    page_size: int,
    current_user: CurrentUser,
) -> Page[EnrollmentOut]:
    await ensure_course_access(db, course_id, current_user)
    rows, total = await list_enrollments_for_course(db, course_id, page, page_size)
    items = [
        EnrollmentOut(
            id=enr.id,
            course_id=enr.course_id,
            user_id=enr.user_id,
            learner_name=name,
            learner_email=email,
            enrolled_by=enr.enrolled_by,
            enrolled_at=enr.enrolled_at,
        )
        for enr, name, email in rows
    ]
    return Page(items=items, total=total, page=page, page_size=page_size)


async def enroll_users(
    db: AsyncSession,
    course_id: uuid.UUID,
    data: EnrollRequest,
    current_user: CurrentUser,
) -> list[EnrollmentOut]:
    await ensure_course_access(db, course_id, current_user)

    if data.all_learners:
        target_users = await list_active_learners(db)
    else:
        unique_ids = list(dict.fromkeys(data.user_ids))
        target_users = await list_users_by_ids(db, unique_ids)
        if len(target_users) != len(unique_ids):
            raise bad_request("One or more user_ids do not exist.")

    created = []
    for user in target_users:
        existing = await get_enrollment(db, course_id, user.id)
        if existing is not None:
            continue
        row = Enrollment(
            course_id=course_id,
            user_id=user.id,
            enrolled_by=current_user.id,
        )
        db.add(row)
        created.append((row, user))

    if not created:
        if not data.all_learners:
            raise conflict("Specified user(s) are already enrolled in this course.")
        return []

    await db.commit()
    results = []
    for row, user in created:
        await db.refresh(row)
        results.append(
            EnrollmentOut(
                id=row.id,
                course_id=row.course_id,
                user_id=row.user_id,
                learner_name=user.full_name,
                learner_email=user.email,
                enrolled_by=row.enrolled_by,
                enrolled_at=row.enrolled_at,
            )
        )
    return results


async def remove_enrollment(
    db: AsyncSession,
    course_id: uuid.UUID,
    user_id: uuid.UUID,
    current_user: CurrentUser,
) -> None:
    await ensure_course_access(db, course_id, current_user)
    enrollment = await get_enrollment(db, course_id, user_id)
    if enrollment is None:
        raise not_found("Enrollment not found.")
    await db.delete(enrollment)
    await db.commit()
