"""Quizzes and questions: business rules and ownership checks. Owner: B2.

Calls repositories; never writes SQL. Tenant methods receive org_id from the token.
"""

import csv
import io
from datetime import UTC, datetime
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUser
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.models.platform import AiJob
from app.models.quizzes import Question, Quiz
from app.repositories import quizzes as repo
from app.repositories.courses import paginate
from app.repositories.documents import enqueue
from app.schemas.common import Page, PageParams
from app.schemas.quizzes import (
    QuestionCreate,
    QuestionOut,
    QuizDetail,
    QuizGenerateRequest,
    QuizOut,
    QuizUpdate,
)
from app.services.courses import require_course, require_topics


async def require_quiz(session: AsyncSession, user: CurrentUser, quiz_id: UUID, lock: str | None = None) -> Quiz:
    quiz = await repo.get_quiz(session, user.org_id, quiz_id, lock)
    if quiz is None:
        raise NotFound("Quiz not found")
    return quiz


async def _require_draft(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> Quiz:
    quiz = await require_quiz(session, user, quiz_id, lock="update")
    if quiz.status != "draft":
        raise Conflict("Only a draft quiz can be edited; unpublish it first")
    return quiz


async def _detail(session: AsyncSession, quiz: Quiz) -> QuizDetail:
    questions = await repo.list_questions(session, quiz.org_id, quiz.id)
    base = QuizOut.model_validate(quiz).model_dump()
    return QuizDetail(**base, questions=[QuestionOut.model_validate(q) for q in questions])


async def list_quizzes(
    session: AsyncSession, user: CurrentUser, course_id: UUID, status: str | None, p: PageParams
) -> Page[QuizOut]:
    await require_course(session, user, course_id)
    if user.role == "learner":
        status = "published"  # learners never see drafts, whatever they ask for
    stmt = repo.quizzes_query(user.org_id, course_id, status)
    rows, total = await paginate(session, stmt, p.offset, p.page_size)
    items = [QuizOut.model_validate(r) for r in rows]
    return Page(items=items, total=total, page=p.page, page_size=p.page_size)


async def generate(session: AsyncSession, user: CurrentUser, course_id: UUID, body: QuizGenerateRequest) -> AiJob:
    await require_course(session, user, course_id)
    await require_topics(session, user.org_id, course_id, body.topic_ids)
    payload = {"course_id": str(course_id), "created_by": str(user.user_id), **body.model_dump(mode="json")}
    job = await enqueue(session, user.org_id, user.user_id, "quiz_generation", payload)
    await session.commit()
    return job


async def regenerate(
    session: AsyncSession, user: CurrentUser, quiz_id: UUID, question_id: UUID, hint: str | None
) -> AiJob:
    await _require_draft(session, user, quiz_id)
    await _require_question(session, user, quiz_id, question_id)
    payload = {"quiz_id": str(quiz_id), "question_id": str(question_id), "hint": hint}
    job = await enqueue(session, user.org_id, user.user_id, "quiz_generation", payload)
    await session.commit()
    return job


async def get_quiz(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> QuizDetail:
    return await _detail(session, await require_quiz(session, user, quiz_id))


async def update_quiz(session: AsyncSession, user: CurrentUser, quiz_id: UUID, body: QuizUpdate) -> QuizDetail:
    quiz = await _require_draft(session, user, quiz_id)
    for key, value in body.model_dump().items():
        setattr(quiz, key, value)
    await session.commit()
    return await _detail(session, quiz)


async def delete_quiz(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> None:
    await session.delete(await require_quiz(session, user, quiz_id, lock="update"))
    await session.commit()


async def _require_question(session: AsyncSession, user: CurrentUser, quiz_id: UUID, question_id: UUID) -> Question:
    question = await repo.get_question(session, user.org_id, quiz_id, question_id)
    if question is None:
        raise NotFound("Question not found")
    return question


async def add_question(session: AsyncSession, user: CurrentUser, quiz_id: UUID, body: QuestionCreate) -> Question:
    quiz = await _require_draft(session, user, quiz_id)
    if body.topic_id:
        await require_topics(session, user.org_id, quiz.course_id, [body.topic_id])
    position = await repo.next_position(session, user.org_id, quiz_id)
    question = Question(org_id=user.org_id, quiz_id=quiz_id, position=position, **body.model_dump())
    session.add(question)
    await session.commit()
    await session.refresh(question)
    return question


async def update_question(
    session: AsyncSession, user: CurrentUser, quiz_id: UUID, question_id: UUID, body: QuestionCreate
) -> Question:
    quiz = await _require_draft(session, user, quiz_id)
    question = await _require_question(session, user, quiz_id, question_id)
    if body.topic_id:
        await require_topics(session, user.org_id, quiz.course_id, [body.topic_id])
    for key, value in body.model_dump().items():
        setattr(question, key, value)
    await session.commit()
    await session.refresh(question)
    return question


async def delete_question(session: AsyncSession, user: CurrentUser, quiz_id: UUID, question_id: UUID) -> None:
    await _require_draft(session, user, quiz_id)
    await session.delete(await _require_question(session, user, quiz_id, question_id))
    await session.commit()


async def publish(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> QuizDetail:
    """Validates every question again, because AI-generated drafts do not pass through the request models."""
    quiz = await _require_draft(session, user, quiz_id)
    questions = await repo.list_questions(session, user.org_id, quiz_id)
    if not questions:
        raise ValidationFailed("A quiz needs at least one question")
    errors = []
    for q in questions:
        data = {name: getattr(q, name) for name in QuestionCreate.model_fields}
        data["points"] = float(q.points)
        try:
            QuestionCreate.model_validate(data)
        except ValidationError as exc:
            errors.append({"question_id": str(q.id), "message": exc.errors()[0]["msg"]})
    if errors:
        raise ValidationFailed("Some questions are invalid", errors)
    quiz.status, quiz.published_at = "published", datetime.now(UTC)
    await session.commit()
    return await _detail(session, quiz)


async def unpublish(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> QuizDetail:
    quiz = await require_quiz(session, user, quiz_id, lock="update")
    if quiz.status != "published":
        raise Conflict("Quiz is not published")
    if await repo.has_attempts(session, user.org_id, quiz_id):
        raise Conflict("Learners have already started this quiz, so it cannot be unpublished")
    quiz.status, quiz.published_at = "draft", None
    await session.commit()
    return await _detail(session, quiz)


def _safe_cell(value: object) -> str:
    """Stop spreadsheet formula injection."""
    text = "" if value is None else str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


async def export_csv(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> str:
    quiz = await require_quiz(session, user, quiz_id)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["question", "type", "option_1", "option_2", "option_3", "option_4", "answer", "points"])
    for q in await repo.list_questions(session, user.org_id, quiz.id):
        options = q.options or [""] * 4
        answer = options[q.correct_index] if q.type == "mcq" else "; ".join(q.accepted_answers or [])
        writer.writerow([_safe_cell(v) for v in (q.text, q.type, *options, answer, q.points)])
    return out.getvalue()
