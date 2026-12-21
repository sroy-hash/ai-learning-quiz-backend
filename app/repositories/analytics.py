"""Real DB-backed analytics & usage queries matching ``01_schema.sql`` v2."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import Topic
from app.models.platform import UsageEvent
from app.models.quizzes import Attempt, AttemptAnswer, Question, Quiz


async def quiz_analytics(session: AsyncSession, quiz_id: UUID) -> dict:
    attempts_stmt = select(
        func.count(Attempt.id),
        func.avg(Attempt.score),
        func.max(Attempt.max_score),
    ).where(Attempt.quiz_id == quiz_id, Attempt.status == "submitted")
    count, avg_score, max_score = (await session.execute(attempts_stmt)).one()

    hardest_stmt = (
        select(
            Question.id,
            Question.text,
            func.count(AttemptAnswer.id).label("total"),
            func.sum(func.cast(AttemptAnswer.is_correct, func.Integer)).label("correct"),
        )
        .join(AttemptAnswer, AttemptAnswer.question_id == Question.id)
        .where(Question.quiz_id == quiz_id)
        .group_by(Question.id, Question.text)
    )
    q_rows = (await session.execute(hardest_stmt)).all()
    hardest = []
    for qid, text, total, correct in q_rows:
        correct_n = int(correct or 0)
        total_n = int(total or 0)
        rate = round(correct_n / total_n, 4) if total_n else 0.0
        hardest.append({"question_id": str(qid), "text": text, "accuracy": rate, "attempts": total_n})
    hardest.sort(key=lambda r: r["accuracy"])

    return {
        "quiz_id": str(quiz_id),
        "submitted_attempts": int(count or 0),
        "average_score": float(avg_score) if avg_score is not None else None,
        "max_score": float(max_score) if max_score is not None else None,
        "questions": hardest,
    }


async def weak_topics(session: AsyncSession, course_id: UUID) -> list[dict]:
    stmt = (
        select(
            Topic.id,
            Topic.title,
            func.count(AttemptAnswer.id).label("total"),
            func.sum(func.cast(AttemptAnswer.is_correct, func.Integer)).label("correct"),
        )
        .join(Question, Question.topic_id == Topic.id)
        .join(AttemptAnswer, AttemptAnswer.question_id == Question.id)
        .where(Topic.course_id == course_id)
        .group_by(Topic.id, Topic.title)
    )
    rows = (await session.execute(stmt)).all()
    out = []
    for tid, title, total, correct in rows:
        total_n = int(total or 0)
        correct_n = int(correct or 0)
        out.append(
            {
                "topic_id": str(tid),
                "title": title,
                "attempts": total_n,
                "accuracy": round(correct_n / total_n, 4) if total_n else 0.0,
            }
        )
    out.sort(key=lambda r: r["accuracy"])
    return out


async def learner_progress(session: AsyncSession, user_id: UUID) -> list[dict]:
    stmt = (
        select(Attempt, Quiz.title, Quiz.course_id)
        .join(Quiz, Quiz.id == Attempt.quiz_id)
        .where(Attempt.user_id == user_id)
        .order_by(Attempt.started_at.desc())
    )
    rows = (await session.execute(stmt)).all()
    return [
        {
            "attempt_id": str(attempt.id),
            "quiz_id": str(attempt.quiz_id),
            "quiz_title": title,
            "course_id": str(course_id),
            "status": attempt.status,
            "score": float(attempt.score) if attempt.score is not None else None,
            "max_score": float(attempt.max_score) if attempt.max_score is not None else None,
            "submitted_at": attempt.submitted_at.isoformat() if attempt.submitted_at else None,
        }
        for attempt, title, course_id in rows
    ]


async def usage_summary(session: AsyncSession) -> list[dict]:
    stmt = (
        select(
            UsageEvent.kind,
            func.count(UsageEvent.id),
            func.sum(UsageEvent.input_tokens),
            func.sum(UsageEvent.output_tokens),
            func.sum(UsageEvent.cost_usd),
        )
        .group_by(UsageEvent.kind)
        .order_by(UsageEvent.kind.asc())
    )
    rows = (await session.execute(stmt)).all()
    return [
        {
            "kind": kind,
            "calls": int(calls or 0),
            "input_tokens": int(inp or 0),
            "output_tokens": int(out or 0),
            "cost_usd": float(cost or 0),
        }
        for kind, calls, inp, out, cost in rows
    ]
