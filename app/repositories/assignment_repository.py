import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assignment import (
    Assignment,
    AssignmentCriterion,
    Submission,
    SubmissionScore,
)
from app.models.reference import User


async def list_assignments(
    db: AsyncSession,
    course_id: uuid.UUID,
    status_filter: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Assignment], int]:
    filters = [Assignment.course_id == course_id]
    if status_filter is not None:
        filters.append(Assignment.status == status_filter)

    count_query = select(func.count(Assignment.id))
    for cond in filters:
        count_query = count_query.where(cond)
    total = (await db.execute(count_query)).scalar_one()

    offset = (page - 1) * page_size
    list_query = select(Assignment)
    for cond in filters:
        list_query = list_query.where(cond)
    list_query = (
        list_query.order_by(Assignment.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    items = list((await db.execute(list_query)).scalars().all())
    return items, total


async def get_assignment_by_id(
    db: AsyncSession,
    assignment_id: uuid.UUID,
) -> Assignment | None:
    result = await db.execute(select(Assignment).where(Assignment.id == assignment_id))
    return result.scalar_one_or_none()


async def list_criteria_for_assignment(
    db: AsyncSession,
    assignment_id: uuid.UUID,
) -> list[AssignmentCriterion]:
    result = await db.execute(
        select(AssignmentCriterion)
        .where(AssignmentCriterion.assignment_id == assignment_id)
        .order_by(AssignmentCriterion.position.asc())
    )
    return list(result.scalars().all())


async def get_existing_submission(
    db: AsyncSession,
    assignment_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Submission | None:
    result = await db.execute(
        select(Submission).where(
            Submission.assignment_id == assignment_id,
            Submission.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()


async def get_submission_by_id(
    db: AsyncSession,
    submission_id: uuid.UUID,
) -> Submission | None:
    result = await db.execute(select(Submission).where(Submission.id == submission_id))
    return result.scalar_one_or_none()


async def list_submissions_for_assignment(
    db: AsyncSession,
    assignment_id: uuid.UUID,
    page: int,
    page_size: int,
) -> tuple[list[tuple[Submission, str | None]], int]:
    total = (
        await db.execute(
            select(func.count(Submission.id)).where(
                Submission.assignment_id == assignment_id
            )
        )
    ).scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        select(Submission, User.full_name)
        .join(User, User.id == Submission.user_id)
        .where(Submission.assignment_id == assignment_id)
        .order_by(Submission.submitted_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    return list(result.all()), total


async def list_scores_for_submissions(
    db: AsyncSession,
    submission_ids: list[uuid.UUID],
) -> list[SubmissionScore]:
    if not submission_ids:
        return []
    result = await db.execute(
        select(SubmissionScore).where(SubmissionScore.submission_id.in_(submission_ids))
    )
    return list(result.scalars().all())
