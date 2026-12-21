from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class HardestQuestionStat(BaseModel):
    question_id: UUID
    position: int
    text: str
    topic_id: UUID | None
    total_answers: int
    wrong_answers: int
    wrong_answer_rate: float


class QuizAnalyticsOut(BaseModel):
    quiz_id: UUID
    quiz_title: str
    attempt_count: int
    average_score: float | None
    min_score: float | None
    max_score: float | None
    score_std_dev: float | None
    max_possible_score: float | None
    hardest_questions: list[HardestQuestionStat]


class WeakTopicStat(BaseModel):
    topic_id: UUID
    topic_title: str
    total_answers: int
    wrong_answers: int
    wrong_answer_rate: float


class CourseWeakTopicsOut(BaseModel):
    course_id: UUID
    topics: list[WeakTopicStat]


class ScoreHistoryPoint(BaseModel):
    attempt_id: UUID
    quiz_id: UUID
    quiz_title: str
    course_id: UUID
    submitted_at: datetime | None
    score: Decimal | None
    max_score: Decimal | None
    percentage: float | None


class LearnerProgressOut(BaseModel):
    user_id: UUID
    submitted_attempts: int
    average_percentage: float | None
    scores_over_time: list[ScoreHistoryPoint]
    weak_topics: list[WeakTopicStat]


class UsageByKind(BaseModel):
    kind: str
    event_count: int
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal


class UsageByDay(BaseModel):
    day: date
    event_count: int
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal


class UsageAnalyticsOut(BaseModel):
    month: str | None
    total_events: int
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: Decimal
    by_kind: list[UsageByKind]
    by_day: list[UsageByDay]
