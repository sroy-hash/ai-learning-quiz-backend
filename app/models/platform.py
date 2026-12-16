"""Platform and AI group: ai_jobs, eval_cases, evaluation_runs, usage_events (Database Schema)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy import CheckConstraint, ForeignKey, Index, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at_col, in_list, org_id_col, uuid_pk

# `evaluation` is in the Backend Guide job table but missing from the Schema (open issue 1).
JOB_TYPES = ("ingest", "quiz_generation", "assignment_generation", "grading", "evaluation")
JOB_STATUSES = ("queued", "running", "succeeded", "failed")
MAX_JOB_ATTEMPTS = 3
# The Schema lists four kinds; assignment_generation and evaluation are added (open issue 4).
USAGE_KINDS = ("embedding", "quiz_generation", "assignment_generation", "tutor", "grading", "evaluation")


class AiJob(Base):
    __tablename__ = "ai_jobs"
    __table_args__ = (
        CheckConstraint(in_list("type", JOB_TYPES), name="type_values"),
        CheckConstraint(in_list("status", JOB_STATUSES), name="status_values"),
        Index("ix_ai_jobs_org_id_status_created_at", "org_id", "status", "created_at"),
        # The worker claims across organisations, so it needs its own index (not in the Schema).
        Index(
            "ix_ai_jobs_queue",
            "run_after",
            "created_at",
            postgresql_where=text("status = 'queued'"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    org_id: Mapped[uuid.UUID] = org_id_col()
    type: Mapped[str] = mapped_column(sa.Text, nullable=False)
    status: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="queued")
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(sa.Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(sa.Uuid, ForeignKey("users.id"))
    # attempts and run_after are additions for retry with growing delay (open issue 2).
    attempts: Mapped[int] = mapped_column(sa.Integer, nullable=False, server_default=text("0"))
    run_after: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    started_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_col()


class EvalCase(Base):
    __tablename__ = "eval_cases"

    id: Mapped[uuid.UUID] = uuid_pk()
    org_id: Mapped[uuid.UUID] = org_id_col()
    course_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    question: Mapped[str] = mapped_column(sa.Text, nullable=False)
    reference_answer: Mapped[str] = mapped_column(sa.Text, nullable=False)
    reference_context: Mapped[str | None] = mapped_column(sa.Text)
    created_at: Mapped[datetime] = created_at_col()


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[uuid.UUID] = uuid_pk()
    org_id: Mapped[uuid.UUID] = org_id_col()
    course_id: Mapped[uuid.UUID | None] = mapped_column(sa.Uuid, ForeignKey("courses.id", ondelete="SET NULL"))
    config: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    metrics: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = created_at_col()


class UsageEvent(Base):
    __tablename__ = "usage_events"
    __table_args__ = (
        CheckConstraint(in_list("kind", USAGE_KINDS), name="kind_values"),
        Index("ix_usage_events_org_id_created_at", "org_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    org_id: Mapped[uuid.UUID] = org_id_col()
    user_id: Mapped[uuid.UUID | None] = mapped_column(sa.Uuid, ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(sa.Text, nullable=False)
    model: Mapped[str] = mapped_column(sa.Text, nullable=False)
    input_tokens: Mapped[int] = mapped_column(sa.Integer, nullable=False, server_default=text("0"))
    output_tokens: Mapped[int] = mapped_column(sa.Integer, nullable=False, server_default=text("0"))
    cost_usd: Mapped[Decimal] = mapped_column(sa.Numeric(10, 6), nullable=False, server_default=text("0"))
    created_at: Mapped[datetime] = created_at_col()
