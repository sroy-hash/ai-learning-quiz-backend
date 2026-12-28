"""Platform, jobs, evaluation, and usage models matching ``01_schema.sql`` v2."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy import CheckConstraint, ForeignKey, Index, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at_col, in_list, updated_at_col, uuid_pk

JOB_TYPES = ("ingest", "quiz_generation", "assignment_generation", "grading", "evaluation")
JOB_STATUSES = ("queued", "running", "succeeded", "failed", "cancelled")
EVAL_RUN_STATUSES = ("queued", "running", "completed", "failed")
MAX_JOB_ATTEMPTS = 3
USAGE_KINDS = (
    "embedding",
    "tutor",
    "quiz_generation",
    "assignment_generation",
    "grading",
    "evaluation",
    "rerank",
)


class AiJob(Base):
    __tablename__ = "ai_jobs"
    __table_args__ = (
        CheckConstraint(in_list("type", JOB_TYPES), name="type_values"),
        CheckConstraint(in_list("status", JOB_STATUSES), name="status_values"),
        CheckConstraint("attempts >= 0", name="attempts_nonneg"),
        CheckConstraint("max_attempts >= 1", name="max_attempts_positive"),
        CheckConstraint("attempts <= max_attempts + 1", name="attempts_le_max"),
        Index(
            "ai_jobs_claim_idx",
            "run_after",
            "created_at",
            postgresql_where=text("status = 'queued'"),
        ),
        Index(
            "ai_jobs_stuck_idx",
            "locked_at",
            postgresql_where=text("status = 'running'"),
        ),
        Index("ai_jobs_creator_idx", "created_by", sa.desc("created_at")),
        Index("ai_jobs_course_idx", "course_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    type: Mapped[str] = mapped_column(sa.Text, nullable=False)
    status: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="queued")
    course_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("courses.id", ondelete="CASCADE")
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(sa.Text)
    attempts: Mapped[int] = mapped_column(sa.Integer, nullable=False, server_default=text("0"))
    max_attempts: Mapped[int] = mapped_column(sa.Integer, nullable=False, server_default=text("3"))
    run_after: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    locked_by: Mapped[str | None] = mapped_column(sa.Text)
    locked_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = created_at_col()
    started_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    updated_at: Mapped[datetime] = updated_at_col()


class EvalCase(Base):
    __tablename__ = "eval_cases"
    __table_args__ = (Index("eval_cases_course_idx", "course_id"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    course_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    question: Mapped[str] = mapped_column(sa.Text, nullable=False)
    reference_answer: Mapped[str] = mapped_column(sa.Text, nullable=False)
    reference_context: Mapped[str | None] = mapped_column(sa.Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = created_at_col()


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"
    __table_args__ = (Index("evaluation_runs_course_idx", "course_id", sa.desc("created_at")),)

    id: Mapped[uuid.UUID] = uuid_pk()
    course_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("courses.id", ondelete="CASCADE")
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("ai_jobs.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="queued")
    config: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    metrics: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = created_at_col()
    finished_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))


class EvaluationResult(Base):
    __tablename__ = "evaluation_results"
    __table_args__ = (Index("evaluation_results_case_idx", "case_id"),)

    run_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("evaluation_runs.id", ondelete="CASCADE"), primary_key=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("eval_cases.id", ondelete="CASCADE"), primary_key=True
    )
    answer: Mapped[str | None] = mapped_column(sa.Text)
    contexts: Mapped[list[str] | None] = mapped_column(JSONB)
    metrics: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(sa.Text)


class UsageEvent(Base):
    __tablename__ = "usage_events"
    __table_args__ = (
        CheckConstraint(in_list("kind", USAGE_KINDS), name="kind_values"),
        CheckConstraint("input_tokens >= 0", name="input_tokens_nonneg"),
        CheckConstraint("output_tokens >= 0", name="output_tokens_nonneg"),
        CheckConstraint("cost_usd >= 0", name="cost_nonneg"),
        CheckConstraint("latency_ms IS NULL OR latency_ms >= 0", name="latency_nonneg"),
        Index("usage_events_created_idx", "created_at"),
        Index("usage_events_user_idx", "user_id", "created_at"),
        Index("usage_events_kind_idx", "kind", "created_at"),
        Index("usage_events_course_idx", "course_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    course_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("courses.id", ondelete="SET NULL")
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("ai_jobs.id", ondelete="SET NULL")
    )
    kind: Mapped[str] = mapped_column(sa.Text, nullable=False)
    model: Mapped[str] = mapped_column(sa.Text, nullable=False)
    input_tokens: Mapped[int] = mapped_column(sa.Integer, nullable=False, server_default=text("0"))
    output_tokens: Mapped[int] = mapped_column(sa.Integer, nullable=False, server_default=text("0"))
    cost_usd: Mapped[Decimal] = mapped_column(sa.Numeric(10, 6), nullable=False, server_default=text("0"))
    latency_ms: Mapped[int | None] = mapped_column(sa.Integer)
    created_at: Mapped[datetime] = created_at_col()
