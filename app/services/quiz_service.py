import csv
import io
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser
from app.core.errors import bad_request, conflict, not_found, unprocessable
from app.core.rbac import ensure_course_access
from app.models.job import AIJob
from app.models.quiz import Question, Quiz
from app.repositories.quiz_repository import (
    course_exists,
    get_next_question_position,
    get_question_by_id,
    get_quiz_by_id,
    list_questions_for_quiz,
    list_quizzes,
    topic_belongs_to_course,
)
from app.schemas.common import Page
from app.schemas.quiz import (
    QuestionCreate,
    QuestionOut,
    QuestionUpdate,
    QuizCreate,
    QuizDetail,
    QuizGenerateRequest,
    QuizOut,
    QuizUpdate,
)
from app.services.job_service import enqueue_job


VALID_QUIZ_STATUSES = ("draft", "published", "archived")


def _to_quiz_out(quiz: Quiz, question_count: int) -> QuizOut:
    return QuizOut(
        id=quiz.id,
        course_id=quiz.course_id,
        title=quiz.title,
        description=quiz.description,
        difficulty=quiz.difficulty,
        status=quiz.status,
        time_limit_minutes=quiz.time_limit_minutes,
        due_at=quiz.due_at,
        published_at=quiz.published_at,
        created_by=quiz.created_by,
        created_at=quiz.created_at,
        updated_at=quiz.updated_at,
        question_count=question_count,
    )


def _to_quiz_detail(quiz: Quiz, questions: list[Question]) -> QuizDetail:
    return QuizDetail(
        id=quiz.id,
        course_id=quiz.course_id,
        title=quiz.title,
        description=quiz.description,
        difficulty=quiz.difficulty,
        status=quiz.status,
        time_limit_minutes=quiz.time_limit_minutes,
        due_at=quiz.due_at,
        published_at=quiz.published_at,
        created_by=quiz.created_by,
        created_at=quiz.created_at,
        updated_at=quiz.updated_at,
        question_count=len(questions),
        questions=[QuestionOut.model_validate(q) for q in questions],
    )


def _validate_question_data(
    q_type: str,
    text: str,
    options: list[str] | None,
    correct_index: int | None,
    accepted_answers: list[str] | None,
) -> list[str]:
    """Return a list of validation errors for a question (empty if valid)."""
    errors = []
    if not text or not text.strip():
        errors.append("Question text is blank.")

    if q_type == "mcq":
        if not isinstance(options, list) or len(options) != 4:
            errors.append("MCQ must have exactly 4 options.")
        elif any(not str(opt).strip() for opt in options):
            errors.append("MCQ options cannot be blank.")
        if correct_index is None or not (0 <= correct_index <= 3):
            errors.append("MCQ correct_index must be between 0 and 3.")
        if accepted_answers is not None:
            errors.append("MCQ must not have accepted_answers.")
    elif q_type == "fill_blank":
        if not isinstance(accepted_answers, list) or len(accepted_answers) < 1:
            errors.append("fill_blank must have at least 1 accepted answer.")
        elif any(not str(ans).strip() for ans in accepted_answers):
            errors.append("accepted_answers cannot contain blank values.")
        if options is not None or correct_index is not None:
            errors.append("fill_blank must not have options or correct_index.")
    else:
        errors.append(f"Invalid question type: {q_type}")

    return errors


async def create_quiz(
    db: AsyncSession,
    course_id: uuid.UUID,
    data: QuizCreate,
    current_user: CurrentUser,
) -> QuizDetail:
    await ensure_course_access(db, course_id, current_user)

    quiz = Quiz(
        course_id=course_id,
        title=data.title.strip(),
        description=data.description,
        difficulty=data.difficulty,
        status="draft",
        time_limit_minutes=data.time_limit_minutes,
        due_at=data.due_at,
        created_by=current_user.id,
    )
    db.add(quiz)
    await db.commit()
    await db.refresh(quiz)
    return _to_quiz_detail(quiz, [])


async def request_quiz_generation(
    db: AsyncSession,
    course_id: uuid.UUID,
    data: QuizGenerateRequest,
    current_user: CurrentUser,
) -> AIJob:
    await ensure_course_access(db, course_id, current_user)

    for topic_id in data.topics:
        if not await topic_belongs_to_course(db, topic_id, course_id):
            raise bad_request(f"Topic {topic_id} does not belong to this course.")

    payload = {
        "course_id": str(course_id),
        "topics": [str(t) for t in data.topics],
        "mcq_count": data.mcq_count,
        "fill_blank_count": data.fill_blank_count,
        "difficulty": data.difficulty,
        "title": data.title,
    }
    return await enqueue_job(
        db=db,
        job_type="quiz_generation",
        payload=payload,
        course_id=course_id,
        created_by=current_user.id,
    )


async def get_course_quizzes(
    db: AsyncSession,
    course_id: uuid.UUID,
    status_filter: str | None,
    page: int,
    page_size: int,
    current_user: CurrentUser,
) -> Page[QuizOut]:
    await ensure_course_access(db, course_id, current_user)

    if status_filter is not None and status_filter not in VALID_QUIZ_STATUSES:
        raise bad_request(f"Invalid status filter. Allowed: {', '.join(VALID_QUIZ_STATUSES)}.")

    # Learners can only ever see published quizzes
    effective_status = "published" if current_user.is_learner else status_filter

    rows, total = await list_quizzes(
        db=db,
        course_id=course_id,
        status_filter=effective_status,
        page=page,
        page_size=page_size,
    )
    items = [_to_quiz_out(quiz, count) for quiz, count in rows]
    return Page(items=items, total=total, page=page, page_size=page_size)


async def get_quiz_detail(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    current_user: CurrentUser | None = None,
) -> QuizDetail:
    quiz = await get_quiz_by_id(db, quiz_id)
    if quiz is None:
        raise not_found("Quiz not found.")
    if current_user is not None:
        await ensure_course_access(db, quiz.course_id, current_user, message="Quiz not found.")
    questions = await list_questions_for_quiz(db, quiz_id)
    return _to_quiz_detail(quiz, questions)


async def update_quiz(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    data: QuizUpdate,
    current_user: CurrentUser | None = None,
) -> QuizDetail:
    quiz = await get_quiz_by_id(db, quiz_id)
    if quiz is None:
        raise not_found("Quiz not found.")
    if current_user is not None:
        await ensure_course_access(db, quiz.course_id, current_user, message="Quiz not found.")

    if quiz.status != "draft":
        raise conflict("Only draft quizzes can be updated. Unpublish the quiz first.")

    if data.title is not None:
        if not data.title.strip():
            raise bad_request("Quiz title cannot be blank.")
        quiz.title = data.title.strip()
    if data.description is not None:
        quiz.description = data.description
    if data.difficulty is not None:
        quiz.difficulty = data.difficulty
    if data.time_limit_minutes is not None:
        quiz.time_limit_minutes = data.time_limit_minutes
    if data.due_at is not None:
        quiz.due_at = data.due_at

    await db.commit()
    await db.refresh(quiz)
    questions = await list_questions_for_quiz(db, quiz_id)
    return _to_quiz_detail(quiz, questions)


async def delete_quiz(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    current_user: CurrentUser | None = None,
) -> None:
    quiz = await get_quiz_by_id(db, quiz_id)
    if quiz is None:
        raise not_found("Quiz not found.")
    if current_user is not None:
        await ensure_course_access(db, quiz.course_id, current_user, message="Quiz not found.")
    await db.delete(quiz)
    await db.commit()


async def add_question(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    data: QuestionCreate,
    current_user: CurrentUser | None = None,
) -> Question:
    quiz = await get_quiz_by_id(db, quiz_id)
    if quiz is None:
        raise not_found("Quiz not found.")
    if current_user is not None:
        await ensure_course_access(db, quiz.course_id, current_user, message="Quiz not found.")

    if data.topic_id is not None:
        if not await topic_belongs_to_course(db, data.topic_id, quiz.course_id):
            raise bad_request("topic_id does not belong to this quiz's course.")

    position = (
        data.position
        if data.position is not None
        else await get_next_question_position(db, quiz_id)
    )

    question = Question(
        quiz_id=quiz.id,
        course_id=quiz.course_id,
        topic_id=data.topic_id,
        position=position,
        type=data.type,
        text=data.text.strip(),
        options=data.options,
        correct_index=data.correct_index,
        accepted_answers=data.accepted_answers,
        explanation=data.explanation,
        difficulty=data.difficulty,
        points=data.points,
    )
    db.add(question)
    await db.commit()
    await db.refresh(question)
    return question


async def update_question(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    question_id: uuid.UUID,
    data: QuestionUpdate,
    current_user: CurrentUser | None = None,
) -> Question:
    quiz = await get_quiz_by_id(db, quiz_id)
    if quiz is None:
        raise not_found("Quiz not found.")
    if current_user is not None:
        await ensure_course_access(db, quiz.course_id, current_user, message="Quiz not found.")

    question = await get_question_by_id(db, quiz_id, question_id)
    if question is None:
        raise not_found("Question not found.")

    updates = data.model_dump(exclude_unset=True)

    if "topic_id" in updates and updates["topic_id"] is not None:
        if not await topic_belongs_to_course(db, updates["topic_id"], quiz.course_id):
            raise bad_request("topic_id does not belong to this quiz's course.")

    # Compute the final question shape before saving so DB constraint always passes
    new_type = updates.get("type", question.type)
    new_text = updates.get("text", question.text)
    new_options = updates.get("options", question.options)
    new_correct_index = updates.get("correct_index", question.correct_index)
    new_accepted = updates.get("accepted_answers", question.accepted_answers)

    errors = _validate_question_data(
        q_type=new_type,
        text=new_text,
        options=new_options,
        correct_index=new_correct_index,
        accepted_answers=new_accepted,
    )
    if errors:
        raise unprocessable("Invalid question data.", details=errors)

    for field_name, value in updates.items():
        if field_name == "text" and isinstance(value, str):
            value = value.strip()
        setattr(question, field_name, value)

    await db.commit()
    await db.refresh(question)
    return question


async def delete_question(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    question_id: uuid.UUID,
    current_user: CurrentUser | None = None,
) -> None:
    quiz = await get_quiz_by_id(db, quiz_id)
    if quiz is None:
        raise not_found("Quiz not found.")
    if current_user is not None:
        await ensure_course_access(db, quiz.course_id, current_user, message="Quiz not found.")
    question = await get_question_by_id(db, quiz_id, question_id)
    if question is None:
        raise not_found("Question not found.")
    await db.delete(question)
    await db.commit()


async def request_question_regeneration(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    question_id: uuid.UUID,
    hint: str | None,
    current_user: CurrentUser,
) -> AIJob:
    quiz = await get_quiz_by_id(db, quiz_id)
    if quiz is None:
        raise not_found("Quiz not found.")
    await ensure_course_access(db, quiz.course_id, current_user, message="Quiz not found.")

    question = await get_question_by_id(db, quiz_id, question_id)
    if question is None:
        raise not_found("Question not found.")

    payload = {
        "mode": "regenerate_question",
        "course_id": str(quiz.course_id),
        "quiz_id": str(quiz.id),
        "question_id": str(question.id),
        "topics": [str(question.topic_id)] if question.topic_id else [],
        "hint": hint,
    }
    return await enqueue_job(
        db=db,
        job_type="quiz_generation",
        payload=payload,
        course_id=quiz.course_id,
        created_by=current_user.id,
    )


async def publish_quiz(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    current_user: CurrentUser | None = None,
) -> QuizDetail:
    quiz = await get_quiz_by_id(db, quiz_id)
    if quiz is None:
        raise not_found("Quiz not found.")
    if current_user is not None:
        await ensure_course_access(db, quiz.course_id, current_user, message="Quiz not found.")

    questions = await list_questions_for_quiz(db, quiz_id)
    if not questions:
        raise unprocessable("Cannot publish a quiz with no questions.")

    validation_errors = []
    for q in questions:
        q_errors = _validate_question_data(
            q_type=q.type,
            text=q.text,
            options=q.options,
            correct_index=q.correct_index,
            accepted_answers=q.accepted_answers,
        )
        for msg in q_errors:
            validation_errors.append({"question_id": str(q.id), "error": msg})

    if validation_errors:
        raise unprocessable(
            "Cannot publish quiz because one or more questions are invalid.",
            details=validation_errors,
        )

    quiz.status = "published"
    quiz.published_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(quiz)
    return _to_quiz_detail(quiz, questions)


async def unpublish_quiz(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    current_user: CurrentUser | None = None,
) -> QuizDetail:
    quiz = await get_quiz_by_id(db, quiz_id)
    if quiz is None:
        raise not_found("Quiz not found.")
    if current_user is not None:
        await ensure_course_access(db, quiz.course_id, current_user, message="Quiz not found.")

    quiz.status = "draft"
    quiz.published_at = None
    await db.commit()
    await db.refresh(quiz)
    questions = await list_questions_for_quiz(db, quiz_id)
    return _to_quiz_detail(quiz, questions)


def export_quiz_csv(detail: QuizDetail) -> str:
    """Format a quiz as a CSV compatible with Microsoft Forms style imports."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([
        "Position",
        "Type",
        "Question",
        "Option 1",
        "Option 2",
        "Option 3",
        "Option 4",
        "Answer",
        "Points",
        "Explanation",
    ])
    for q in detail.questions:
        opts = q.options or ["", "", "", ""]
        opts = (opts + ["", "", "", ""])[:4]
        if q.type == "mcq" and q.correct_index is not None:
            answer = opts[q.correct_index]
        else:
            answer = " | ".join(q.accepted_answers or [])
        writer.writerow([
            q.position,
            q.type,
            q.text,
            opts[0],
            opts[1],
            opts[2],
            opts[3],
            answer,
            str(q.points),
            q.explanation or "",
        ])
    return buffer.getvalue()
