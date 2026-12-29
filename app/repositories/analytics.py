"""Real DB-backed analytics & usage queries matching ``01_schema.sql`` v2."""

from collections import Counter
from datetime import datetime
from statistics import mean, median
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import Topic
from app.models.platform import UsageEvent
from app.models.quizzes import Attempt, AttemptAnswer, Question, Quiz


async def quiz_analytics(session: AsyncSession, quiz_id: UUID) -> dict:
    """Scores in percent and, per question, how many of all who handed in were right. No answer counts as wrong."""
    done = (Attempt.quiz_id == quiz_id, Attempt.status == "submitted")
    rows = (await session.execute(select(Attempt.score, Attempt.max_score).where(*done))).all()
    open_count = await session.scalar(
        select(func.count()).where(Attempt.quiz_id == quiz_id, Attempt.status == "in_progress")
    )
    percents = sorted(float(score / maximum * 100) if maximum else 0.0 for score, maximum in rows)

    answers = (
        select(AttemptAnswer.question_id, AttemptAnswer.answer, AttemptAnswer.is_correct)
        .join(Attempt, Attempt.id == AttemptAnswer.attempt_id)
        .where(*done)
    )
    correct: Counter[UUID] = Counter()
    answered: Counter[UUID] = Counter()
    wrong: dict[UUID, Counter[str]] = {}
    questions = {
        q.id: q for q in await session.scalars(select(Question).where(Question.quiz_id == quiz_id).order_by(Question.position))
    }
    for question_id, answer, is_correct in (await session.execute(answers)).all():
        index, question = answer.get("selected_index"), questions[question_id]
        given = question.options[index] if question.options and index is not None else " ".join(answer.get("text", "").split())
        if not given:
            continue
        answered[question_id] += 1
        if is_correct:
            correct[question_id] += 1
        else:
            wrong.setdefault(question_id, Counter())[given] += 1

    def row(q: Question) -> dict:
        common = wrong[q.id].most_common(1)[0] if q.id in wrong else None
        return {
            "question_id": str(q.id),
            "position": q.position,
            "text": q.text,
            "accuracy": round(correct[q.id] / len(rows), 4) if rows else 0.0,
            "attempts": len(rows),
            "answered": answered[q.id],
            "most_common_wrong_answer": {"text": common[0], "count": common[1]} if common else None,
        }

    scores = [float(score) for score, _ in rows]
    return {
        "quiz_id": str(quiz_id),
        "submitted_attempts": len(rows),
        "open_attempts": int(open_count or 0),
        "average_score": sum(scores) / len(scores) if scores else None,
        "max_score": max((float(maximum) for _, maximum in rows), default=None),
        "average_percent": round(mean(percents), 1) if percents else None,
        "median_percent": round(median(percents), 1) if percents else None,
        "lowest_percent": round(percents[0], 1) if percents else None,
        "highest_percent": round(percents[-1], 1) if percents else None,
        # How many scored 0-19, 20-39, 40-59, 60-79 and 80-100 percent.
        "distribution": [sum(min(int(p // 20), 4) == band for p in percents) for band in range(5)],
        "questions": sorted((row(q) for q in questions.values()), key=lambda r: r["accuracy"]),
    }


async def weak_topics(session: AsyncSession, course_id: UUID) -> list[dict]:
    stmt = (
        select(
            Topic.id,
            Topic.title,
            func.count(AttemptAnswer.id).label("total"),
            func.count().filter(AttemptAnswer.is_correct.is_(True)).label("correct"),
        )
        .join(Question, Question.topic_id == Topic.id)
        .join(AttemptAnswer, AttemptAnswer.question_id == Question.id)
        .where(Topic.course_id == course_id, AttemptAnswer.is_correct.is_not(None))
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


async def usage_summary(session: AsyncSession, start: datetime, end: datetime) -> dict:
    """Tokens and cost of one period, by kind and by day (UTC)."""
    period = (UsageEvent.created_at >= start, UsageEvent.created_at < end)
    totals = (
        func.count(UsageEvent.id).label("calls"),
        func.coalesce(func.sum(UsageEvent.input_tokens), 0).label("input_tokens"),
        func.coalesce(func.sum(UsageEvent.output_tokens), 0).label("output_tokens"),
        func.coalesce(func.sum(UsageEvent.cost_usd), 0).label("cost_usd"),
    )

    def numbers(row) -> dict:
        return {
            "calls": int(row.calls),
            "input_tokens": int(row.input_tokens),
            "output_tokens": int(row.output_tokens),
            "cost_usd": float(row.cost_usd),
        }

    day = func.date(func.timezone("UTC", UsageEvent.created_at)).label("day")
    by_kind = (
        await session.execute(
            select(UsageEvent.kind, *totals).where(*period).group_by(UsageEvent.kind).order_by(UsageEvent.kind)
        )
    ).all()
    by_day = (await session.execute(select(day, *totals).where(*period).group_by(day).order_by(day))).all()
    total = (await session.execute(select(*totals).where(*period))).one()
    return {
        "total": numbers(total),
        "by_kind": [{"kind": r.kind, **numbers(r)} for r in by_kind],
        "by_day": [{"day": r.day.isoformat(), **numbers(r)} for r in by_day],
    }
