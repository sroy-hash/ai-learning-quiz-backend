"""Attempts and marking: business rules and ownership checks aligned to ``01_schema.sql`` v2."""

import random
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUser
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.models.quizzes import Attempt, AttemptAnswer, Question, Quiz
from app.repositories import attempts as repo
from app.repositories import quizzes as quiz_repo
from app.schemas.attempts import (
    AnswerSave,
    AttemptQuestion,
    AttemptResult,
    AttemptStart,
    AttemptSummary,
    QuestionResult,
)
from app.schemas.common import Page, PageParams
from app.services.courses import require_course
from app.services.quizzes import require_quiz, require_quiz_access


def _public(q: Question) -> dict:
    return {"id": q.id, "type": q.type, "text": q.text, "options": q.options, "points": float(q.points)}


async def _ordered(session: AsyncSession, attempt: Attempt) -> list[Question]:
    by_id = {str(q.id): q for q in await quiz_repo.list_questions(session, attempt.quiz_id)}
    return [by_id[i] for i in attempt.question_order if i in by_id]


def _is_late(attempt: Attempt, quiz: Quiz) -> bool:
    """Past the due date or the time limit."""
    end = attempt.submitted_at
    if end is None:
        return False
    limit = quiz.time_limit_minutes
    over_time = limit is not None and end > attempt.started_at + timedelta(minutes=limit)
    return over_time or (quiz.due_at is not None and end > quiz.due_at)


def _summary(attempt: Attempt, quiz: Quiz) -> AttemptSummary:
    return AttemptSummary(
        id=attempt.id,
        quiz_id=quiz.id,
        quiz_title=quiz.title,
        user_id=attempt.user_id,
        status=attempt.status,
        started_at=attempt.started_at,
        submitted_at=attempt.submitted_at,
        score=float(attempt.score) if attempt.score is not None else None,
        max_score=float(attempt.max_score) if attempt.max_score is not None else None,
        is_late=_is_late(attempt, quiz),
    )


async def start(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> AttemptStart:
    quiz = await require_quiz(session, quiz_id, lock="share")
    await require_course(session, user, quiz.course_id)
    if quiz.status != "published":
        raise NotFound("Quiz not found")
    if quiz.due_at and datetime.now(UTC) > quiz.due_at:
        raise Conflict("The due date for this quiz has passed")
    questions = await quiz_repo.list_questions(session, quiz_id)
    random.shuffle(questions)
    attempt = Attempt(
        quiz_id=quiz_id, user_id=user.user_id, question_order=[str(q.id) for q in questions]
    )
    session.add(attempt)
    try:
        await session.flush()
    except IntegrityError as exc:  # unique (quiz_id, user_id), also covers two simultaneous requests
        await session.rollback()
        raise Conflict("You have already attempted this quiz") from exc
    await session.refresh(attempt)
    result_out = AttemptStart(
        id=attempt.id,
        quiz_id=quiz_id,
        started_at=attempt.started_at,
        time_limit_minutes=quiz.time_limit_minutes,
        due_at=quiz.due_at,
        questions=[AttemptQuestion(**_public(q)) for q in questions],
    )
    await session.commit()
    return result_out


async def _require_own_open(session: AsyncSession, user: CurrentUser, attempt_id: UUID) -> Attempt:
    """Row lock: a save or a second submit waits, then sees 'submitted'."""
    attempt = await repo.get_attempt(session, attempt_id, lock=True)
    if attempt is None or attempt.user_id != user.user_id:
        raise NotFound("Attempt not found")
    quiz = await require_quiz(session, attempt.quiz_id)
    await require_course(session, user, quiz.course_id)  # un-enrolled learners lose access
    if attempt.status != "in_progress":
        raise Conflict("This attempt has already been submitted")
    return attempt


async def save_answers(session: AsyncSession, user: CurrentUser, attempt_id: UUID, body: AnswerSave) -> None:
    attempt = await _require_own_open(session, user, attempt_id)
    questions = {q.id: q for q in await _ordered(session, attempt)}
    existing = await repo.answers(session, attempt_id)
    for item in body.answers:
        q = questions.get(item.question_id)
        if q is None:
            raise ValidationFailed("Question is not part of this attempt")
        if (q.type == "mcq") != (item.selected_index is not None):
            raise ValidationFailed("Use selected_index for mcq and text for fill_blank")
        value = item.model_dump(exclude={"question_id"}, exclude_none=True)
        if q.id in existing:
            existing[q.id].answer = value
        else:
            existing[q.id] = AttemptAnswer(
                attempt_id=attempt_id,
                question_id=q.id,
                quiz_id=attempt.quiz_id,
                answer=value,
            )
            session.add(existing[q.id])
    await session.commit()


def _normalise(text: str) -> str:
    return " ".join(text.split()).casefold()


def is_correct(question: Question, answer: dict) -> bool:
    if question.type == "mcq":
        return answer.get("selected_index") == question.correct_index
    return _normalise(answer.get("text", "")) in {_normalise(a) for a in question.accepted_answers or []}


async def submit(session: AsyncSession, user: CurrentUser, attempt_id: UUID) -> AttemptResult:
    """Marking happens here, on the server, from saved answers. Late work is accepted and flagged."""
    attempt = await _require_own_open(session, user, attempt_id)
    saved = await repo.answers(session, attempt_id)
    score, maximum = Decimal(0), Decimal(0)
    for q in await _ordered(session, attempt):
        maximum += q.points
        row = saved.get(q.id)
        if row:
            row.is_correct = is_correct(q, row.answer)
            row.points_awarded = q.points if row.is_correct else Decimal(0)
            score += row.points_awarded
    submitted_at = await session.scalar(select(func.now()))
    attempt.status, attempt.score, attempt.max_score = "submitted", score, maximum
    attempt.submitted_at = submitted_at
    await session.commit()
    return await result(session, user, attempt_id)


async def result(session: AsyncSession, user: CurrentUser, attempt_id: UUID) -> AttemptResult:
    attempt = await repo.get_attempt(session, attempt_id)
    if attempt is None or (user.role == "learner" and attempt.user_id != user.user_id):
        raise NotFound("Attempt not found")
    quiz = await require_quiz(session, attempt.quiz_id)
    if user.role != "learner":  # learners were matched to their own attempt above
        await require_course(session, user, quiz.course_id)
    saved = await repo.answers(session, attempt_id)
    submitted = attempt.status == "submitted"
    items = []
    for q in await _ordered(session, attempt):
        row = saved.get(q.id)
        data = _public(q) | {"answer": row.answer if row else None}
        if submitted:  # answers and explanations are revealed only now
            data |= {
                "is_correct": bool(row and row.is_correct),
                "points_awarded": float(row.points_awarded or 0) if row else 0,
                "correct_index": q.correct_index,
                "accepted_answers": q.accepted_answers,
                "explanation": q.explanation,
            }
        items.append(QuestionResult(**data))
    return AttemptResult(**_summary(attempt, quiz).model_dump(), questions=items)


async def _page(session: AsyncSession, stmt, p: PageParams) -> Page[AttemptSummary]:
    total = await session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = (await session.execute(stmt.offset(p.offset).limit(p.page_size))).all()
    items = [_summary(a, q) for a, q in rows]
    return Page(items=items, total=total or 0, page=p.page, page_size=p.page_size)


async def for_quiz(session: AsyncSession, user: CurrentUser, quiz_id: UUID, p: PageParams) -> Page[AttemptSummary]:
    await require_quiz_access(session, user, quiz_id)
    return await _page(session, repo.summaries_query(quiz_id=quiz_id), p)


async def mine(session: AsyncSession, user: CurrentUser, p: PageParams) -> Page[AttemptSummary]:
    return await _page(session, repo.summaries_query(user_id=user.user_id), p)
