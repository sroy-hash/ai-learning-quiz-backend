"""Quizzes and questions: business rules and ownership checks aligned to ``01_schema.sql`` v2."""

import csv
import io
from datetime import UTC, datetime
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUser
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.models.platform import AiJob
from app.models.quizzes import Question, QuestionSource, Quiz
from app.repositories import quizzes as repo
from app.repositories.courses import paginate
from app.repositories.documents import enqueue
from app.schemas.common import Page, PageParams
from app.schemas.quizzes import (
    QuestionCreate,
    QuestionOut,
    QuizCreate,
    QuizDetail,
    QuizGenerateRequest,
    QuizOut,
    QuizUpdate,
    SourcePassage,
)
from app.services.courses import require_course, require_documents, require_topics, topic_scope


async def require_quiz(session: AsyncSession, quiz_id: UUID, lock: str | None = None) -> Quiz:
    quiz = await repo.get_quiz(session, quiz_id, lock)
    if quiz is None:
        raise NotFound("Quiz not found")
    return quiz


async def require_quiz_access(
    session: AsyncSession, user: CurrentUser, quiz_id: UUID, lock: str | None = None
) -> Quiz:
    """The quiz, if this user may work with its course (a trainer only sees their own courses)."""
    quiz = await require_quiz(session, quiz_id, lock)
    await require_course(session, user, quiz.course_id)
    return quiz


async def _require_draft(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> Quiz:
    quiz = await require_quiz_access(session, user, quiz_id, lock="update")
    if quiz.status != "draft":
        raise Conflict("Only a draft quiz can be edited; unpublish it first")
    return quiz


async def _require_unanswered(session: AsyncSession, quiz_id: UUID) -> None:
    """Scores that learners already have must keep their meaning."""
    if await repo.has_attempts(session, quiz_id):
        raise Conflict(
            "Learners have already taken this quiz, so only its wording can change. Duplicate the quiz to change more."
        )


async def _detail(session: AsyncSession, quiz: Quiz) -> QuizDetail:
    questions = [QuestionOut.model_validate(q) for q in await repo.list_questions(session, quiz.id)]
    sources = await repo.sources(session, quiz.id)
    for question in questions:
        question.sources = [SourcePassage(**s) for s in sources.get(question.id, [])]
    base = QuizOut.model_validate(quiz).model_dump()
    return QuizDetail(**base, locked=await repo.has_attempts(session, quiz.id), questions=questions)


async def list_quizzes(
    session: AsyncSession, user: CurrentUser, course_id: UUID, status: str | None, p: PageParams
) -> Page[QuizOut]:
    await require_course(session, user, course_id)
    if user.role == "learner":
        status = "published"  # learners never see drafts, whatever they ask for
    stmt = repo.quizzes_query(course_id, status)
    rows, total = await paginate(session, stmt, p.offset, p.page_size)
    items = [QuizOut.model_validate(r) for r in rows]
    return Page(items=items, total=total, page=p.page, page_size=p.page_size)


async def create_quiz(session: AsyncSession, user: CurrentUser, course_id: UUID, body: QuizCreate) -> QuizDetail:
    await require_course(session, user, course_id)
    quiz = Quiz(course_id=course_id, created_by=user.user_id, **body.model_dump())
    session.add(quiz)
    await session.commit()
    await session.refresh(quiz)
    return await _detail(session, quiz)


async def generate(session: AsyncSession, user: CurrentUser, course_id: UUID, body: QuizGenerateRequest) -> AiJob:
    await require_course(session, user, course_id)
    topic_ids = await topic_scope(session, course_id, body.topic_ids)
    await require_documents(session, course_id, body.document_ids)
    payload = {"course_id": str(course_id), "created_by": str(user.user_id), **body.model_dump(mode="json")}
    payload["topic_ids"] = [str(t) for t in topic_ids]
    job = await enqueue(session, user.user_id, "quiz_generation", payload, course_id=course_id)
    await session.commit()
    return job


async def regenerate(
    session: AsyncSession, user: CurrentUser, quiz_id: UUID, question_id: UUID, hint: str | None
) -> AiJob:
    quiz = await _require_draft(session, user, quiz_id)
    await _require_unanswered(session, quiz_id)
    await _require_question(session, quiz_id, question_id)
    payload = {"quiz_id": str(quiz_id), "question_id": str(question_id), "hint": hint}
    job = await enqueue(session, user.user_id, "quiz_generation", payload, course_id=quiz.course_id)
    await session.commit()
    return job


async def get_quiz(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> QuizDetail:
    quiz = await require_quiz_access(session, user, quiz_id)
    if user.role == "learner" and quiz.status != "published":
        raise NotFound("Quiz not found")
    return await _detail(session, quiz)


async def update_quiz(session: AsyncSession, user: CurrentUser, quiz_id: UUID, body: QuizUpdate) -> QuizDetail:
    quiz = await _require_draft(session, user, quiz_id)
    for key, value in body.model_dump().items():
        setattr(quiz, key, value)
    await session.commit()
    return await _detail(session, quiz)


async def delete_quiz(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> None:
    await session.delete(await require_quiz_access(session, user, quiz_id, lock="update"))
    await session.commit()


async def _require_question(session: AsyncSession, quiz_id: UUID, question_id: UUID) -> Question:
    question = await repo.get_question(session, quiz_id, question_id)
    if question is None:
        raise NotFound("Question not found")
    return question


async def add_question(session: AsyncSession, user: CurrentUser, quiz_id: UUID, body: QuestionCreate) -> Question:
    quiz = await _require_draft(session, user, quiz_id)
    await _require_unanswered(session, quiz_id)
    if body.topic_id:
        await require_topics(session, quiz.course_id, [body.topic_id])
    position = await repo.next_position(session, quiz_id)
    question = Question(quiz_id=quiz_id, course_id=quiz.course_id, position=position, **body.model_dump())
    session.add(question)
    await session.commit()
    await session.refresh(question)
    return question


async def update_question(
    session: AsyncSession, user: CurrentUser, quiz_id: UUID, question_id: UUID, body: QuestionCreate
) -> Question:
    quiz = await _require_draft(session, user, quiz_id)
    question = await _require_question(session, quiz_id, question_id)
    if body.topic_id:
        await require_topics(session, quiz.course_id, [body.topic_id])
    same_marking = all(
        getattr(question, key) == getattr(body, key) for key in ("type", "correct_index", "accepted_answers")
    )
    swapped = question.options != body.options and set(question.options or []) == set(body.options or [])
    if not same_marking or swapped or float(question.points) != body.points:
        await _require_unanswered(session, quiz_id)
    if question.text != body.text:
        question.embedding = None  # it described the old wording
    for key, value in body.model_dump().items():
        setattr(question, key, value)
    await session.commit()
    await session.refresh(question)
    return question


async def delete_question(session: AsyncSession, user: CurrentUser, quiz_id: UUID, question_id: UUID) -> None:
    await _require_draft(session, user, quiz_id)
    await _require_unanswered(session, quiz_id)
    await session.delete(await _require_question(session, quiz_id, question_id))
    await session.flush()
    for position, question in enumerate(await repo.list_questions(session, quiz_id), start=1):
        question.position = position  # no holes
    await session.commit()


async def reorder(session: AsyncSession, user: CurrentUser, quiz_id: UUID, question_ids: list[UUID]) -> QuizDetail:
    quiz = await _require_draft(session, user, quiz_id)
    questions = {q.id: q for q in await repo.list_questions(session, quiz_id)}
    if len(question_ids) != len(questions) or set(question_ids) != set(questions):
        raise Conflict("The questions of this quiz have changed. Load the quiz again.")
    for position, question_id in enumerate(question_ids, start=1):
        questions[question_id].position = position
    await session.commit()
    return await _detail(session, quiz)


async def duplicate(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> QuizDetail:
    """A new draft with the same questions. The due date is not copied: it belongs to the old round."""
    quiz = await require_quiz_access(session, user, quiz_id)
    copy = Quiz(
        course_id=quiz.course_id, created_by=user.user_id, title=f"{quiz.title[:193]} (copy)",
        description=quiz.description, difficulty=quiz.difficulty, time_limit_minutes=quiz.time_limit_minutes,
    )
    session.add(copy)
    await session.flush()
    sources = await repo.sources(session, quiz_id)
    same = (*QuestionCreate.model_fields, "difficulty", "embedding")
    for position, old in enumerate(await repo.list_questions(session, quiz_id), start=1):
        new = Question(
            quiz_id=copy.id, course_id=copy.course_id, position=position, **{name: getattr(old, name) for name in same}
        )
        session.add(new)
        await session.flush()
        session.add_all(QuestionSource(question_id=new.id, chunk_id=s["chunk_id"]) for s in sources.get(old.id, []))
    await session.commit()
    await session.refresh(copy)
    return await _detail(session, copy)


async def publish(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> QuizDetail:
    """Validates every question again, because AI-generated drafts do not pass through request models."""
    quiz = await _require_draft(session, user, quiz_id)
    questions = await repo.list_questions(session, quiz_id)
    if not questions:
        raise ValidationFailed("A quiz needs at least one question")
    if quiz.due_at and quiz.due_at <= datetime.now(UTC):
        raise Conflict("The due date has already passed. Choose a later one or remove it.")
    errors = []
    for number, q in enumerate(questions, start=1):
        data = {name: getattr(q, name) for name in QuestionCreate.model_fields}
        data["points"] = float(q.points)
        try:
            QuestionCreate.model_validate(data)
        except ValidationError as exc:
            problem = exc.errors()[0]["msg"].removeprefix("Value error, ")
            errors.append({"question_id": str(q.id), "message": f"Question {number}: {problem}"})
    if errors:
        raise ValidationFailed("Some questions are invalid", errors)
    quiz.status, quiz.published_at = "published", datetime.now(UTC)
    await session.commit()
    return await _detail(session, quiz)


async def unpublish(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> QuizDetail:
    quiz = await require_quiz_access(session, user, quiz_id, lock="update")
    if quiz.status != "published":
        raise Conflict("Quiz is not published")
    quiz.status, quiz.published_at = "draft", None
    await session.commit()
    return await _detail(session, quiz)


def _safe_cell(value: object) -> str:
    """Stop spreadsheet formula injection."""
    text = "" if value is None else str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


async def export_json(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> str:
    return (await get_quiz(session, user, quiz_id)).model_dump_json(indent=2, exclude={"locked"})


async def export_csv(session: AsyncSession, user: CurrentUser, quiz_id: UUID) -> str:
    quiz = await require_quiz_access(session, user, quiz_id)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["question", "type", "option_1", "option_2", "option_3", "option_4", "answer", "points"])
    for q in await repo.list_questions(session, quiz.id):
        options = q.options or [""] * 4
        answer = options[q.correct_index] if q.type == "mcq" else "; ".join(q.accepted_answers or [])
        writer.writerow([_safe_cell(v) for v in (q.text, q.type, *options, answer, q.points)])
    return out.getvalue()
