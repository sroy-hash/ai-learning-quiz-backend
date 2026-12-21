import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.quiz import Question, Quiz
from app.models.reference import Course, Topic


async def course_exists(db: AsyncSession, course_id: uuid.UUID) -> bool:
    result = await db.execute(select(Course.id).where(Course.id == course_id))
    return result.scalar_one_or_none() is not None


async def topic_belongs_to_course(
    db: AsyncSession,
    topic_id: uuid.UUID,
    course_id: uuid.UUID,
) -> bool:
    result = await db.execute(
        select(Topic.id).where(Topic.id == topic_id, Topic.course_id == course_id)
    )
    return result.scalar_one_or_none() is not None


async def list_quizzes(
    db: AsyncSession,
    course_id: uuid.UUID,
    status_filter: str | None,
    page: int,
    page_size: int,
) -> tuple[list[tuple[Quiz, int]], int]:
    filters = [Quiz.course_id == course_id]
    if status_filter is not None:
        filters.append(Quiz.status == status_filter)

    count_query = select(func.count(Quiz.id))
    for cond in filters:
        count_query = count_query.where(cond)
    total = (await db.execute(count_query)).scalar_one()

    offset = (page - 1) * page_size
    list_query = select(Quiz)
    for cond in filters:
        list_query = list_query.where(cond)
    list_query = list_query.order_by(Quiz.created_at.desc()).offset(offset).limit(page_size)
    quizzes = list((await db.execute(list_query)).scalars().all())

    if not quizzes:
        return [], total

    quiz_ids = [q.id for q in quizzes]
    q_counts_result = await db.execute(
        select(Question.quiz_id, func.count(Question.id))
        .where(Question.quiz_id.in_(quiz_ids))
        .group_by(Question.quiz_id)
    )
    counts_map = {row[0]: int(row[1]) for row in q_counts_result.all()}

    return [(q, counts_map.get(q.id, 0)) for q in quizzes], total


async def get_quiz_by_id(db: AsyncSession, quiz_id: uuid.UUID) -> Quiz | None:
    result = await db.execute(select(Quiz).where(Quiz.id == quiz_id))
    return result.scalar_one_or_none()


async def list_questions_for_quiz(db: AsyncSession, quiz_id: uuid.UUID) -> list[Question]:
    result = await db.execute(
        select(Question)
        .where(Question.quiz_id == quiz_id)
        .order_by(Question.position.asc())
    )
    return list(result.scalars().all())


async def get_question_by_id(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    question_id: uuid.UUID,
) -> Question | None:
    result = await db.execute(
        select(Question).where(Question.id == question_id, Question.quiz_id == quiz_id)
    )
    return result.scalar_one_or_none()


async def get_next_question_position(db: AsyncSession, quiz_id: uuid.UUID) -> int:
    result = await db.execute(
        select(func.coalesce(func.max(Question.position), 0)).where(
            Question.quiz_id == quiz_id
        )
    )
    return int(result.scalar_one()) + 1
