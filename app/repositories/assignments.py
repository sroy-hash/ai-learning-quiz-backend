"""Assignments, criteria, submissions, and scores repository (``01_schema.sql`` v2)."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import Select, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.accounts import User
from app.models.assignments import (
    Assignment,
    AssignmentCriterion,
    Submission,
    SubmissionScore,
)


async def create_assignment(
    session: AsyncSession,
    *,
    course_id: UUID,
    title: str,
    instructions: str,
    tasks: list[dict[str, Any]],
    criteria: list[dict[str, Any]],
    model_answer: str | None = None,
    created_by: UUID | None = None,
    due_at=None,
) -> Assignment:
    assignment = Assignment(
        course_id=course_id,
        title=title,
        instructions=instructions,
        tasks=tasks,
        model_answer=model_answer,
        status="draft",
        due_at=due_at,
        created_by=created_by,
    )
    session.add(assignment)
    await session.flush()

    for pos, crit in enumerate(criteria, start=1):
        session.add(
            AssignmentCriterion(
                assignment_id=assignment.id,
                position=pos,
                name=crit["name"],
                description=crit.get("description"),
                max_marks=Decimal(str(crit["max_marks"])),
            )
        )
    await session.flush()
    await session.refresh(assignment)
    return assignment


async def get_assignment(session: AsyncSession, assignment_id: UUID, *, lock: bool = False) -> Assignment | None:
    stmt = select(Assignment).where(Assignment.id == assignment_id)
    if lock:
        stmt = stmt.with_for_update()
    return (await session.execute(stmt)).scalar_one_or_none()


async def replace_criteria(session: AsyncSession, assignment_id: UUID, criteria: list[dict[str, Any]]) -> None:
    await session.execute(delete(AssignmentCriterion).where(AssignmentCriterion.assignment_id == assignment_id))
    session.add_all(
        AssignmentCriterion(assignment_id=assignment_id, position=pos, **crit)
        for pos, crit in enumerate(criteria, start=1)
    )


async def has_submissions(session: AsyncSession, assignment_id: UUID) -> bool:
    stmt = select(Submission.id).where(Submission.assignment_id == assignment_id).limit(1)
    return (await session.execute(stmt)).first() is not None


def assignments_query(course_id: UUID, status: str | None = None) -> Select:
    stmt = select(Assignment).where(Assignment.course_id == course_id)
    if status:
        stmt = stmt.where(Assignment.status == status)
    return stmt.order_by(Assignment.created_at.desc(), Assignment.id)


async def list_criteria(session: AsyncSession, assignment_id: UUID) -> list[AssignmentCriterion]:
    stmt = (
        select(AssignmentCriterion)
        .where(AssignmentCriterion.assignment_id == assignment_id)
        .order_by(AssignmentCriterion.position.asc())
    )
    return list((await session.execute(stmt)).scalars().all())


async def get_submission(session: AsyncSession, submission_id: UUID, *, lock: bool = False) -> Submission | None:
    stmt = select(Submission).where(Submission.id == submission_id)
    if lock:
        stmt = stmt.with_for_update()
    return (await session.execute(stmt)).scalar_one_or_none()


async def get_user_submission(
    session: AsyncSession,
    *,
    assignment_id: UUID,
    user_id: UUID,
    lock: bool = False,
) -> Submission | None:
    stmt = select(Submission).where(
        Submission.assignment_id == assignment_id,
        Submission.user_id == user_id,
    )
    if lock:
        stmt = stmt.with_for_update()
    return (await session.execute(stmt)).scalar_one_or_none()


def submissions_query(assignment_id: UUID) -> Select:
    return (
        select(Submission)
        .where(Submission.assignment_id == assignment_id)
        .order_by(Submission.submitted_at.desc(), Submission.id)
    )


async def scores_by_submission(session: AsyncSession, submission_ids: list[UUID]) -> dict[UUID, list[SubmissionScore]]:
    grouped: dict[UUID, list[SubmissionScore]] = {}
    for score in await session.scalars(select(SubmissionScore).where(SubmissionScore.submission_id.in_(submission_ids))):
        grouped.setdefault(score.submission_id, []).append(score)
    return grouped


async def learner_names(session: AsyncSession, user_ids: list[UUID]) -> dict[UUID, str]:
    rows = await session.execute(select(User.id, User.full_name).where(User.id.in_(user_ids)))
    return {user_id: name for user_id, name in rows}


async def list_submission_scores(session: AsyncSession, submission_id: UUID) -> list[SubmissionScore]:
    stmt = select(SubmissionScore).where(SubmissionScore.submission_id == submission_id)
    return list((await session.execute(stmt)).scalars().all())


async def add_submission(session: AsyncSession, **values: Any) -> Submission:
    """Raises IntegrityError when the learner has already submitted."""
    submission = Submission(status="submitted", **values)
    session.add(submission)
    await session.flush()
    return submission


async def replace_submission(session: AsyncSession, submission: Submission, **values: Any) -> None:
    """New work in place of the old; the AI's marks belonged to the old work."""
    await session.execute(delete(SubmissionScore).where(SubmissionScore.submission_id == submission.id))
    for key, value in values.items():
        setattr(submission, key, value)
    submission.status, submission.ai_grade, submission.submitted_at = "submitted", None, datetime.now(UTC)


def add_score(session: AsyncSession, **values: Any) -> None:
    session.add(SubmissionScore(**values))
