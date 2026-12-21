import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attempt import Attempt, AttemptAnswer
from app.models.quiz import Question, Quiz
from app.models.reference import Topic
from app.models.usage import UsageEvent


async def get_submitted_attempts_for_quiz(
    db: AsyncSession,
    quiz_id: uuid.UUID,
) -> list[Attempt]:
    result = await db.execute(
        select(Attempt).where(
            Attempt.quiz_id == quiz_id,
            Attempt.status == "submitted",
        )
    )
    return list(result.scalars().all())


async def get_question_answer_stats_for_quiz(
    db: AsyncSession,
    quiz_id: uuid.UUID,
) -> list[dict]:
    """Return answer counts and wrong counts per question across submitted attempts."""
    questions_res = await db.execute(
        select(Question)
        .where(Question.quiz_id == quiz_id)
        .order_by(Question.position.asc())
    )
    questions = list(questions_res.scalars().all())

    answers_res = await db.execute(
        select(AttemptAnswer.question_id, AttemptAnswer.is_correct)
        .join(Attempt, Attempt.id == AttemptAnswer.attempt_id)
        .where(
            AttemptAnswer.quiz_id == quiz_id,
            Attempt.status == "submitted",
            AttemptAnswer.is_correct.is_not(None),
        )
    )

    counts: dict[uuid.UUID, dict[str, int]] = {}
    for qid, is_correct in answers_res.all():
        entry = counts.setdefault(qid, {"total": 0, "wrong": 0})
        entry["total"] += 1
        if not is_correct:
            entry["wrong"] += 1

    stats = []
    for q in questions:
        c = counts.get(q.id, {"total": 0, "wrong": 0})
        total = c["total"]
        wrong = c["wrong"]
        rate = round(wrong / total, 4) if total > 0 else 0.0
        stats.append(
            {
                "question_id": q.id,
                "position": q.position,
                "text": q.text,
                "topic_id": q.topic_id,
                "total_answers": total,
                "wrong_answers": wrong,
                "wrong_answer_rate": rate,
            }
        )

    stats.sort(key=lambda item: (-item["wrong_answer_rate"], -item["wrong_answers"], item["position"]))
    return stats


async def get_weak_topics_for_course(
    db: AsyncSession,
    course_id: uuid.UUID,
) -> list[dict]:
    rows = await db.execute(
        select(Topic.id, Topic.title, AttemptAnswer.is_correct)
        .join(Question, Question.topic_id == Topic.id)
        .join(AttemptAnswer, AttemptAnswer.question_id == Question.id)
        .join(Attempt, Attempt.id == AttemptAnswer.attempt_id)
        .where(
            Topic.course_id == course_id,
            Attempt.status == "submitted",
            AttemptAnswer.is_correct.is_not(None),
        )
    )

    agg: dict[uuid.UUID, dict] = {}
    for topic_id, topic_title, is_correct in rows.all():
        entry = agg.setdefault(
            topic_id,
            {"topic_id": topic_id, "topic_title": topic_title, "total": 0, "wrong": 0},
        )
        entry["total"] += 1
        if not is_correct:
            entry["wrong"] += 1

    result = []
    for entry in agg.values():
        total = entry["total"]
        wrong = entry["wrong"]
        result.append(
            {
                "topic_id": entry["topic_id"],
                "topic_title": entry["topic_title"],
                "total_answers": total,
                "wrong_answers": wrong,
                "wrong_answer_rate": round(wrong / total, 4) if total > 0 else 0.0,
            }
        )

    result.sort(key=lambda item: (-item["wrong_answer_rate"], -item["wrong_answers"]))
    return result


async def get_learner_attempts_with_quiz(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> list[tuple[Attempt, Quiz]]:
    result = await db.execute(
        select(Attempt, Quiz)
        .join(Quiz, Quiz.id == Attempt.quiz_id)
        .where(Attempt.user_id == user_id, Attempt.status == "submitted")
        .order_by(Attempt.submitted_at.asc())
    )
    return list(result.all())


async def get_learner_weak_topics(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> list[dict]:
    rows = await db.execute(
        select(Topic.id, Topic.title, AttemptAnswer.is_correct)
        .join(Question, Question.topic_id == Topic.id)
        .join(AttemptAnswer, AttemptAnswer.question_id == Question.id)
        .join(Attempt, Attempt.id == AttemptAnswer.attempt_id)
        .where(
            Attempt.user_id == user_id,
            Attempt.status == "submitted",
            AttemptAnswer.is_correct.is_not(None),
        )
    )

    agg: dict[uuid.UUID, dict] = {}
    for topic_id, topic_title, is_correct in rows.all():
        entry = agg.setdefault(
            topic_id,
            {"topic_id": topic_id, "topic_title": topic_title, "total": 0, "wrong": 0},
        )
        entry["total"] += 1
        if not is_correct:
            entry["wrong"] += 1

    result = []
    for entry in agg.values():
        total = entry["total"]
        wrong = entry["wrong"]
        result.append(
            {
                "topic_id": entry["topic_id"],
                "topic_title": entry["topic_title"],
                "total_answers": total,
                "wrong_answers": wrong,
                "wrong_answer_rate": round(wrong / total, 4) if total > 0 else 0.0,
            }
        )

    result.sort(key=lambda item: (-item["wrong_answer_rate"], -item["wrong_answers"]))
    return result


async def get_usage_events_in_range(
    db: AsyncSession,
    start_dt: datetime | None,
    end_dt: datetime | None,
) -> list[UsageEvent]:
    query = select(UsageEvent)
    if start_dt is not None:
        query = query.where(UsageEvent.created_at >= start_dt)
    if end_dt is not None:
        query = query.where(UsageEvent.created_at < end_dt)
    query = query.order_by(UsageEvent.created_at.asc())
    return list((await db.execute(query)).scalars().all())
