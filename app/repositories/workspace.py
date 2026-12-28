"""Everything the website's lists and dashboards show, read in a fixed number of queries.

Only rows of the given courses are returned, so the caller decides what a user may see.
"""

from uuid import UUID

from sqlalchemy import Integer, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.accounts import User
from app.models.assignments import Assignment, AssignmentCriterion, Submission, SubmissionScore
from app.models.content import Document, Enrollment, Topic
from app.models.quizzes import Attempt, AttemptAnswer, Question, Quiz
from app.repositories.courses import courses_query

# The newest rows only: older ones stay reachable through the paged endpoints of each quiz and assignment.
MAX_ROWS = 1000


async def _counts(session: AsyncSession, column, *where) -> dict[UUID, int]:
    rows = await session.execute(select(column, func.count()).where(*where).group_by(column))
    return dict(rows.all())


async def courses(session: AsyncSession, learner_id: UUID | None, owner_id: UUID | None) -> list[dict]:
    rows = list(await session.scalars(courses_query(learner_id, owner_id)))
    ids = [c.id for c in rows]
    owners = {c.created_by for c in rows if c.created_by}
    names = dict((await session.execute(select(User.id, User.full_name).where(User.id.in_(owners)))).all())
    ready = await _counts(session, Document.course_id, Document.course_id.in_(ids), Document.status == "ready")
    enrolled = await _counts(session, Enrollment.course_id, Enrollment.course_id.in_(ids))
    return [
        {
            "id": c.id,
            "title": c.title,
            "description": c.description,
            "creator_name": names.get(c.created_by),
            "created_at": c.created_at,
            "ready_document_count": ready.get(c.id, 0),
            "enrollment_count": enrolled.get(c.id, 0),
        }
        for c in rows
    ]


async def enrolled_users(session: AsyncSession, course_ids: list[UUID]) -> dict[UUID, list[UUID]]:
    stmt = select(Enrollment.course_id, Enrollment.user_id).where(Enrollment.course_id.in_(course_ids))
    out: dict[UUID, list[UUID]] = {}
    for course_id, user_id in (await session.execute(stmt)).all():
        out.setdefault(course_id, []).append(user_id)
    return out


async def topics(session: AsyncSession, course_ids: list[UUID]) -> list[dict]:
    stmt = (
        select(Topic.id, Topic.course_id, Topic.title, Topic.position)
        .where(Topic.course_id.in_(course_ids))
        .order_by(Topic.course_id, Topic.position)
    )
    rows = (await session.execute(stmt)).all()
    ids = [r.id for r in rows]
    questions = await _counts(session, Question.topic_id, Question.topic_id.in_(ids))
    documents = await _counts(session, Document.topic_id, Document.topic_id.in_(ids))
    return [
        {**r._mapping, "question_count": questions.get(r.id, 0), "document_count": documents.get(r.id, 0)}
        for r in rows
    ]


async def quizzes(session: AsyncSession, course_ids: list[UUID], published_only: bool) -> list[dict]:
    stmt = select(Quiz).where(Quiz.course_id.in_(course_ids)).order_by(Quiz.created_at.desc())
    if published_only:
        stmt = stmt.where(Quiz.status == "published")
    rows = list(await session.scalars(stmt))
    questions = await _counts(session, Question.quiz_id, Question.quiz_id.in_([q.id for q in rows]))
    return [
        {
            "id": q.id,
            "course_id": q.course_id,
            "title": q.title,
            "description": q.description,
            "difficulty": q.difficulty,
            "status": q.status,
            "time_limit_minutes": q.time_limit_minutes,
            "due_at": q.due_at,
            "question_count": questions.get(q.id, 0),
        }
        for q in rows
    ]


async def attempts(session: AsyncSession, course_ids: list[UUID], user_id: UUID | None) -> list[dict]:
    stmt = (
        select(Attempt, Quiz.title, Quiz.course_id, User.full_name)
        .join(Quiz, Quiz.id == Attempt.quiz_id)
        .join(User, User.id == Attempt.user_id)
        .where(Quiz.course_id.in_(course_ids))
        .order_by(Attempt.started_at.desc())
        .limit(MAX_ROWS)
    )
    if user_id:
        stmt = stmt.where(Attempt.user_id == user_id)
    rows = (await session.execute(stmt)).all()
    marked = select(
        AttemptAnswer.attempt_id,
        func.count().label("answered"),
        func.count().filter(AttemptAnswer.is_correct.is_(True)).label("correct"),
    ).where(AttemptAnswer.attempt_id.in_([a.id for a, *_ in rows]))
    answers = {r.attempt_id: r for r in (await session.execute(marked.group_by(AttemptAnswer.attempt_id))).all()}
    return [
        {
            "id": a.id,
            "quiz_id": a.quiz_id,
            "quiz_title": title,
            "course_id": course_id,
            "user_id": a.user_id,
            "user_name": name,
            "status": a.status,
            "started_at": a.started_at,
            "submitted_at": a.submitted_at,
            "score": a.score,
            "max_score": a.max_score,
            "question_count": len(a.question_order),
            "answered_count": answers[a.id].answered if a.id in answers else 0,
            "correct_count": answers[a.id].correct if a.id in answers else 0,
        }
        for a, title, course_id, name in rows
    ]


async def topic_accuracy(session: AsyncSession, course_ids: list[UUID], user_id: UUID | None) -> list[dict]:
    """How often each topic's questions were answered correctly, in submitted attempts."""
    stmt = (
        select(
            Topic.id.label("topic_id"),
            Topic.course_id,
            Topic.title,
            func.count().label("answered"),
            func.sum(case((AttemptAnswer.is_correct.is_(True), 1), else_=0)).cast(Integer).label("correct"),
        )
        .join(Question, Question.topic_id == Topic.id)
        .join(AttemptAnswer, AttemptAnswer.question_id == Question.id)
        .join(Attempt, Attempt.id == AttemptAnswer.attempt_id)
        .where(Topic.course_id.in_(course_ids), Attempt.status == "submitted")
        .group_by(Topic.id, Topic.course_id, Topic.title)
    )
    if user_id:
        stmt = stmt.where(Attempt.user_id == user_id)
    return [dict(r._mapping) for r in (await session.execute(stmt)).all()]


async def assignments(session: AsyncSession, course_ids: list[UUID], published_only: bool) -> list[dict]:
    marks = (
        select(AssignmentCriterion.assignment_id, func.sum(AssignmentCriterion.max_marks).label("total"))
        .group_by(AssignmentCriterion.assignment_id)
        .subquery()
    )
    stmt = (
        select(
            Assignment.id,
            Assignment.course_id,
            Assignment.title,
            Assignment.instructions,
            Assignment.status,
            Assignment.due_at,
            Assignment.created_at,
            func.coalesce(marks.c.total, 0).label("total_marks"),
        )
        .outerjoin(marks, marks.c.assignment_id == Assignment.id)
        .where(Assignment.course_id.in_(course_ids))
        .order_by(Assignment.created_at.desc())
    )
    if published_only:
        stmt = stmt.where(Assignment.status == "published")
    return [dict(r._mapping) for r in (await session.execute(stmt)).all()]


async def submissions(session: AsyncSession, assignment_ids: list[UUID], user_id: UUID | None) -> list[dict]:
    """A learner (``user_id``) gets their own rows, with marks only after the trainer has finalised them."""
    stmt = (
        select(Submission, User.full_name)
        .join(User, User.id == Submission.user_id)
        .where(Submission.assignment_id.in_(assignment_ids))
        .order_by(Submission.submitted_at.desc())
        .limit(MAX_ROWS)
    )
    if user_id:
        stmt = stmt.where(Submission.user_id == user_id)
    rows = (await session.execute(stmt)).all()
    ai_marks: dict = {}
    if not user_id:
        totals = (
            select(SubmissionScore.submission_id, func.sum(SubmissionScore.ai_score))
            .where(SubmissionScore.submission_id.in_([s.id for s, _ in rows]), SubmissionScore.ai_score.is_not(None))
            .group_by(SubmissionScore.submission_id)
        )
        ai_marks = dict((await session.execute(totals)).all())
    return [
        {
            "id": s.id,
            "assignment_id": s.assignment_id,
            "user_id": s.user_id,
            "user_name": name,
            "status": s.status if s.status == "graded" or not user_id else "submitted",
            "is_late": s.is_late,
            "submitted_at": s.submitted_at,
            "final_marks": s.final_marks if s.status == "graded" else None,
            "ai_marks": ai_marks.get(s.id),
        }
        for s, name in rows
    ]


async def documents(session: AsyncSession, course_ids: list[UUID]) -> list[dict]:
    stmt = (
        select(
            Document.id,
            Document.course_id,
            Document.filename,
            Document.size_bytes,
            Document.status,
            Document.error_message,
            Document.page_count,
            Document.chunk_count,
            Document.created_at,
            User.full_name.label("uploaded_by_name"),
        )
        .outerjoin(User, User.id == Document.uploaded_by)
        .where(Document.course_id.in_(course_ids))
        .order_by(Document.created_at.desc())
        .limit(MAX_ROWS)
    )
    return [dict(r._mapping) for r in (await session.execute(stmt)).all()]


__all__ = [
    "assignments",
    "attempts",
    "courses",
    "documents",
    "enrolled_users",
    "quizzes",
    "submissions",
    "topic_accuracy",
    "topics",
]
