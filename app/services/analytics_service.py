import math
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser
from app.core.errors import bad_request, not_found
from app.core.rbac import ensure_course_access
from app.repositories.analytics_repository import (
    get_learner_attempts_with_quiz,
    get_learner_weak_topics,
    get_question_answer_stats_for_quiz,
    get_submitted_attempts_for_quiz,
    get_usage_events_in_range,
    get_weak_topics_for_course,
)
from app.repositories.quiz_repository import course_exists, get_quiz_by_id
from app.schemas.analytics import (
    CourseWeakTopicsOut,
    HardestQuestionStat,
    LearnerProgressOut,
    QuizAnalyticsOut,
    ScoreHistoryPoint,
    UsageAnalyticsOut,
    UsageByDay,
    UsageByKind,
    WeakTopicStat,
)


def _compute_std_dev(values: list[float], mean: float) -> float:
    if len(values) <= 1:
        return 0.0
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    return round(math.sqrt(variance), 4)


def _parse_month_range(month: str | None) -> tuple[datetime | None, datetime | None]:
    if not month:
        return None, None
    if not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", month):
        raise bad_request("Invalid month format. Expected YYYY-MM (e.g. 2026-12).")

    year = int(month[:4])
    mon = int(month[5:7])
    start_dt = datetime(year, mon, 1, tzinfo=timezone.utc)
    if mon == 12:
        end_dt = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
    else:
        end_dt = datetime(year, mon + 1, 1, tzinfo=timezone.utc)
    return start_dt, end_dt


async def get_quiz_analytics(
    db: AsyncSession,
    quiz_id: uuid.UUID,
    current_user: CurrentUser | None = None,
) -> QuizAnalyticsOut:
    quiz = await get_quiz_by_id(db, quiz_id)
    if quiz is None:
        raise not_found("Quiz not found.")
    if current_user is not None:
        await ensure_course_access(db, quiz.course_id, current_user, message="Quiz not found.")

    attempts = await get_submitted_attempts_for_quiz(db, quiz_id)
    scores = [float(a.score) for a in attempts if a.score is not None]
    max_scores = [float(a.max_score) for a in attempts if a.max_score is not None]

    if scores:
        avg_score = round(sum(scores) / len(scores), 4)
        min_score = round(min(scores), 4)
        max_score = round(max(scores), 4)
        std_dev = _compute_std_dev(scores, avg_score)
    else:
        avg_score = None
        min_score = None
        max_score = None
        std_dev = None

    q_stats_raw = await get_question_answer_stats_for_quiz(db, quiz_id)
    q_stats = [HardestQuestionStat(**item) for item in q_stats_raw]

    return QuizAnalyticsOut(
        quiz_id=quiz.id,
        quiz_title=quiz.title,
        attempt_count=len(attempts),
        average_score=avg_score,
        min_score=min_score,
        max_score=max_score,
        score_std_dev=std_dev,
        max_possible_score=max(max_scores) if max_scores else None,
        hardest_questions=q_stats,
    )


async def get_course_weak_topics(
    db: AsyncSession,
    course_id: uuid.UUID,
    current_user: CurrentUser | None = None,
) -> CourseWeakTopicsOut:
    if current_user is not None:
        await ensure_course_access(db, course_id, current_user)
    elif not await course_exists(db, course_id):
        raise not_found("Course not found.")

    topics_raw = await get_weak_topics_for_course(db, course_id)
    return CourseWeakTopicsOut(
        course_id=course_id,
        topics=[WeakTopicStat(**item) for item in topics_raw],
    )


async def get_learner_progress(
    db: AsyncSession,
    current_user: CurrentUser,
) -> LearnerProgressOut:
    attempts_with_quiz = await get_learner_attempts_with_quiz(db, current_user.id)

    history = []
    percentages = []
    for att, quiz in attempts_with_quiz:
        pct = None
        if att.score is not None and att.max_score is not None and att.max_score > 0:
            pct = round((float(att.score) / float(att.max_score)) * 100, 2)
            percentages.append(pct)
        history.append(
            ScoreHistoryPoint(
                attempt_id=att.id,
                quiz_id=quiz.id,
                quiz_title=quiz.title,
                course_id=quiz.course_id,
                submitted_at=att.submitted_at,
                score=att.score,
                max_score=att.max_score,
                percentage=pct,
            )
        )

    avg_pct = round(sum(percentages) / len(percentages), 2) if percentages else None
    weak_topics_raw = await get_learner_weak_topics(db, current_user.id)

    return LearnerProgressOut(
        user_id=current_user.id,
        submitted_attempts=len(attempts_with_quiz),
        average_percentage=avg_pct,
        scores_over_time=history,
        weak_topics=[WeakTopicStat(**item) for item in weak_topics_raw],
    )


async def get_usage_analytics(
    db: AsyncSession,
    month: str | None,
) -> UsageAnalyticsOut:
    start_dt, end_dt = _parse_month_range(month)
    events = await get_usage_events_in_range(db, start_dt, end_dt)

    total_input = 0
    total_output = 0
    total_cost = Decimal("0")

    by_kind_map: dict[str, dict] = {}
    by_day_map: dict = {}

    for ev in events:
        total_input += ev.input_tokens
        total_output += ev.output_tokens
        ev_cost = Decimal(str(ev.cost_usd))
        total_cost += ev_cost

        kind_entry = by_kind_map.setdefault(
            ev.kind,
            {
                "kind": ev.kind,
                "event_count": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "cost_usd": Decimal("0"),
            },
        )
        kind_entry["event_count"] += 1
        kind_entry["input_tokens"] += ev.input_tokens
        kind_entry["output_tokens"] += ev.output_tokens
        kind_entry["cost_usd"] += ev_cost

        ev_day = ev.created_at.date()
        day_entry = by_day_map.setdefault(
            ev_day,
            {
                "day": ev_day,
                "event_count": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "cost_usd": Decimal("0"),
            },
        )
        day_entry["event_count"] += 1
        day_entry["input_tokens"] += ev.input_tokens
        day_entry["output_tokens"] += ev.output_tokens
        day_entry["cost_usd"] += ev_cost

    by_kind = [
        UsageByKind(**entry)
        for entry in sorted(by_kind_map.values(), key=lambda x: x["kind"])
    ]
    by_day = [
        UsageByDay(**entry)
        for entry in sorted(by_day_map.values(), key=lambda x: x["day"])
    ]

    return UsageAnalyticsOut(
        month=month,
        total_events=len(events),
        total_input_tokens=total_input,
        total_output_tokens=total_output,
        total_cost_usd=total_cost,
        by_kind=by_kind,
        by_day=by_day,
    )
