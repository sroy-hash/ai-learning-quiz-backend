import random
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser
from app.core.errors import bad_request, conflict, not_found, unprocessable
from app.core.rbac import ensure_course_access
from app.models.attempt import Attempt, AttemptAnswer
from app.repositories.attempt_repository import (
    get_attempt_answers,
    get_attempt_by_id,
    get_existing_attempt,
    is_user_enrolled,
    list_quiz_attempts,
    list_user_attempts,
)
from app.repositories.quiz_repository import get_quiz_by_id, list_questions_for_quiz
from app.schemas.attempt import (
    AnswerSave,
    AttemptQuestionResult,
    AttemptResult,
    AttemptStart,
    AttemptSummary,
    LearnerQuestionOut,
)
from app.schemas.common import Page
from app.services.marking_service import grade_question_answer


def _is_attempt_late(attempt: Attempt, reference_time: datetime | None = None) -> bool:
    if attempt.expires_at is None:
        return False
    check_time = reference_time or attempt.submitted_at
    if check_time is None:
        return False
    return check_time > attempt.expires_at


async def start_attempt(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    current_user: CurrentUser,
) -> AttemptStart:
    quiz = await get_quiz_by_id(db, quiz_id)
    if quiz is None or quiz.status != "published":
        raise not_found("Published quiz not found.")

    if not await is_user_enrolled(db, quiz.course_id, current_user.id):
        raise not_found("Published quiz not found.")

    existing = await get_existing_attempt(db, quiz_id, current_user.id)
    if existing is not None:
        raise conflict("You have already attempted this quiz.")

    questions = await list_questions_for_quiz(db, quiz_id)
    if not questions:
        raise unprocessable("This quiz has no questions yet.")

    # Shuffle question order per learner without modifying the quiz itself
    question_order = [q.id for q in questions]
    random.shuffle(question_order)
    question_map = {q.id: q for q in questions}

    now = datetime.now(timezone.utc)
    expires_at = (
        now + timedelta(minutes=quiz.time_limit_minutes)
        if quiz.time_limit_minutes is not None
        else None
    )

    attempt = Attempt(
        quiz_id=quiz.id,
        user_id=current_user.id,
        status="in_progress",
        question_order=[str(qid) for qid in question_order],
        started_at=now,
        expires_at=expires_at,
    )
    db.add(attempt)
    try:
        await db.commit()
        await db.refresh(attempt)
    except IntegrityError as error:
        await db.rollback()
        raise conflict("You have already attempted this quiz.") from error

    ordered_questions = []
    for idx, qid in enumerate(question_order, start=1):
        q = question_map[qid]
        ordered_questions.append(
            LearnerQuestionOut(
                id=q.id,
                position=idx,
                type=q.type,
                text=q.text,
                options=q.options if q.type == "mcq" else None,
                difficulty=q.difficulty,
                points=q.points,
            )
        )

    return AttemptStart(
        id=attempt.id,
        quiz_id=attempt.quiz_id,
        status=attempt.status,
        question_order=question_order,
        started_at=attempt.started_at,
        expires_at=attempt.expires_at,
        questions=ordered_questions,
    )


async def save_answers(
    db: AsyncSession,
    attempt_id: uuid.UUID,
    data: AnswerSave,
    current_user: CurrentUser,
) -> None:
    attempt = await get_attempt_by_id(db, attempt_id)
    if attempt is None or attempt.user_id != current_user.id:
        raise not_found("Attempt not found.")

    if attempt.status != "in_progress":
        raise conflict("Cannot modify answers after submitting the attempt.")

    now = datetime.now(timezone.utc)
    if attempt.expires_at is not None and now > attempt.expires_at:
        raise conflict("Attempt time limit has expired. Submit your saved answers.")

    questions = await list_questions_for_quiz(db, attempt.quiz_id)
    valid_question_ids = {q.id for q in questions}

    existing_answers = await get_attempt_answers(db, attempt.id)
    answer_map = {a.question_id: a for a in existing_answers}

    for item in data.answers:
        if item.question_id not in valid_question_ids:
            raise bad_request(f"Question {item.question_id} does not belong to this quiz.")

        existing = answer_map.get(item.question_id)
        if existing is None:
            new_row = AttemptAnswer(
                attempt_id=attempt.id,
                question_id=item.question_id,
                quiz_id=attempt.quiz_id,
                answer=item.answer,
                answered_at=now,
            )
            db.add(new_row)
            answer_map[item.question_id] = new_row
        else:
            existing.answer = item.answer
            existing.answered_at = now

    await db.commit()


async def _build_attempt_result(
    db: AsyncSession,
    attempt: Attempt,
    hide_answers: bool,
) -> AttemptResult:
    questions = await list_questions_for_quiz(db, attempt.quiz_id)
    question_map = {q.id: q for q in questions}
    saved_answers = await get_attempt_answers(db, attempt.id)
    answer_map = {a.question_id: a for a in saved_answers}

    ordered_ids = []
    for raw_id in attempt.question_order or []:
        qid = uuid.UUID(str(raw_id))
        if qid in question_map:
            ordered_ids.append(qid)
    # Include any question not yet listed in question_order just in case
    for q in questions:
        if q.id not in ordered_ids:
            ordered_ids.append(q.id)

    question_results = []
    for qid in ordered_ids:
        q = question_map[qid]
        ans = answer_map.get(qid)
        question_results.append(
            AttemptQuestionResult(
                question_id=q.id,
                type=q.type,
                text=q.text,
                options=q.options if q.type == "mcq" else None,
                submitted_answer=ans.answer if ans is not None else None,
                is_correct=None if hide_answers else (ans.is_correct if ans is not None else False),
                points_awarded=(
                    None
                    if hide_answers
                    else (ans.points_awarded if ans is not None else Decimal("0"))
                ),
                max_points=Decimal(str(q.points)),
                correct_index=None if hide_answers else q.correct_index,
                accepted_answers=None if hide_answers else q.accepted_answers,
                explanation=None if hide_answers else q.explanation,
            )
        )

    return AttemptResult(
        id=attempt.id,
        quiz_id=attempt.quiz_id,
        user_id=attempt.user_id,
        status=attempt.status,
        started_at=attempt.started_at,
        expires_at=attempt.expires_at,
        submitted_at=attempt.submitted_at,
        is_late=_is_attempt_late(attempt),
        score=None if hide_answers else attempt.score,
        max_score=None if hide_answers else attempt.max_score,
        questions=question_results,
    )


async def submit_attempt(
    db: AsyncSession,
    attempt_id: uuid.UUID,
    current_user: CurrentUser,
) -> AttemptResult:
    attempt = await get_attempt_by_id(db, attempt_id)
    if attempt is None or attempt.user_id != current_user.id:
        raise not_found("Attempt not found.")

    if attempt.status == "submitted":
        raise conflict("This attempt has already been submitted.")

    questions = await list_questions_for_quiz(db, attempt.quiz_id)
    saved_answers = await get_attempt_answers(db, attempt.id)
    answer_map = {a.question_id: a for a in saved_answers}

    total_score = Decimal("0")
    max_score = Decimal("0")

    for q in questions:
        max_score += Decimal(str(q.points))
        ans = answer_map.get(q.id)
        submitted_val = ans.answer if ans is not None else None
        is_correct, awarded = grade_question_answer(q, submitted_val)
        total_score += awarded

        if ans is not None:
            ans.is_correct = is_correct
            ans.points_awarded = awarded
        # Note: attempt_answers.answer is JSONB NOT NULL in Postgres, so unanswered
        # questions are left without a row; _build_attempt_result reports them as
        # is_correct=False with 0 points.

    attempt.status = "submitted"
    attempt.submitted_at = datetime.now(timezone.utc)
    attempt.score = total_score
    attempt.max_score = max_score

    await db.commit()
    await db.refresh(attempt)
    return await _build_attempt_result(db, attempt, hide_answers=False)


async def get_attempt_detail(
    db: AsyncSession,
    attempt_id: uuid.UUID,
    current_user: CurrentUser,
) -> AttemptResult:
    attempt = await get_attempt_by_id(db, attempt_id)
    if attempt is None:
        raise not_found("Attempt not found.")

    if current_user.is_learner and attempt.user_id != current_user.id:
        raise not_found("Attempt not found.")
    if current_user.role == "trainer":
        quiz = await get_quiz_by_id(db, attempt.quiz_id)
        if quiz is None:
            raise not_found("Attempt not found.")
        await ensure_course_access(db, quiz.course_id, current_user, message="Attempt not found.")

    # Never reveal correct answers, explanations, or scores while learner is still taking the quiz
    hide_answers = current_user.is_learner and attempt.status != "submitted"
    return await _build_attempt_result(db, attempt, hide_answers=hide_answers)


async def get_quiz_attempt_summaries(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    page: int,
    page_size: int,
    current_user: CurrentUser | None = None,
) -> Page[AttemptSummary]:
    quiz = await get_quiz_by_id(db, quiz_id)
    if quiz is None:
        raise not_found("Quiz not found.")
    if current_user is not None:
        await ensure_course_access(db, quiz.course_id, current_user, message="Quiz not found.")

    rows, total = await list_quiz_attempts(db, quiz_id, page, page_size)
    items = [
        AttemptSummary(
            id=att.id,
            quiz_id=att.quiz_id,
            quiz_title=quiz_title,
            user_id=att.user_id,
            learner_name=learner_name,
            status=att.status,
            started_at=att.started_at,
            submitted_at=att.submitted_at,
            score=att.score,
            max_score=att.max_score,
        )
        for att, quiz_title, learner_name in rows
    ]
    return Page(items=items, total=total, page=page, page_size=page_size)


async def get_my_attempt_summaries(
    db: AsyncSession,
    current_user: CurrentUser,
    page: int,
    page_size: int,
) -> Page[AttemptSummary]:
    rows, total = await list_user_attempts(db, current_user.id, page, page_size)
    items = [
        AttemptSummary(
            id=att.id,
            quiz_id=att.quiz_id,
            quiz_title=quiz_title,
            user_id=att.user_id,
            learner_name=learner_name,
            status=att.status,
            started_at=att.started_at,
            submitted_at=att.submitted_at,
            score=att.score,
            max_score=att.max_score,
        )
        for att, quiz_title, learner_name in rows
    ]
    return Page(items=items, total=total, page=page, page_size=page_size)
