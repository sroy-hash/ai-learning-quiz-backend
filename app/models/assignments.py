"""Assignment models matching ``01_schema.sql`` v2 (single organisation: Nisum)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at_col, in_list, updated_at_col, uuid_pk

ASSIGNMENT_STATUSES = ("draft", "published", "archived")
SUBMISSION_STATUSES = ("submitted", "ai_graded", "graded")


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (
        CheckConstraint("length(btrim(title)) > 0", name="title_nonempty"),
        CheckConstraint("jsonb_typeof(tasks) = 'array'", name="tasks_array"),
        CheckConstraint(in_list("status", ASSIGNMENT_STATUSES), name="status_values"),
        Index("assignments_course_status_idx", "course_id", "status"),
        Index("assignments_created_by_idx", "created_by"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    course_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(sa.Text, nullable=False)
    instructions: Mapped[str] = mapped_column(sa.Text, nullable=False)
    tasks: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    model_answer: Mapped[str | None] = mapped_column(sa.Text)  # trainer-only outline
    status: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="draft")
    due_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class AssignmentCriterion(Base):
    __tablename__ = "assignment_criteria"
    __table_args__ = (
        UniqueConstraint(
            "assignment_id",
            "position",
            name="uq_assignment_criteria_assignment_id_position",
            deferrable=True,
            initially="DEFERRED",
        ),
        CheckConstraint("position >= 1", name="position_positive"),
        CheckConstraint("max_marks > 0", name="max_marks_positive"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    name: Mapped[str] = mapped_column(sa.Text, nullable=False)
    description: Mapped[str | None] = mapped_column(sa.Text)
    max_marks: Mapped[Decimal] = mapped_column(sa.Numeric(6, 2), nullable=False)


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        UniqueConstraint("id", "assignment_id", name="uq_submissions_id_assignment_id"),
        UniqueConstraint("assignment_id", "user_id", name="uq_submissions_assignment_id_user_id"),
        CheckConstraint(in_list("status", SUBMISSION_STATUSES), name="status_values"),
        CheckConstraint("text_answer IS NOT NULL OR file_path IS NOT NULL", name="has_content"),
        CheckConstraint("final_marks IS NULL OR final_marks >= 0", name="final_marks_nonneg"),
        CheckConstraint(
            "status <> 'graded' OR (final_marks IS NOT NULL AND graded_at IS NOT NULL)",
            name="graded_complete",
        ),
        Index("submissions_user_idx", "user_id"),
        Index("submissions_status_idx", "assignment_id", "status"),
        Index("submissions_graded_by_idx", "graded_by"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    text_answer: Mapped[str | None] = mapped_column(sa.Text)
    file_path: Mapped[str | None] = mapped_column(sa.Text)
    is_late: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, server_default=text("false"))
    status: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="submitted")
    ai_grade: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    final_marks: Mapped[Decimal | None] = mapped_column(sa.Numeric(6, 2))
    feedback: Mapped[str | None] = mapped_column(sa.Text)
    graded_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    submitted_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    graded_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    updated_at: Mapped[datetime] = updated_at_col()


class SubmissionScore(Base):
    __tablename__ = "submission_scores"
    __table_args__ = (
        ForeignKeyConstraint(
            ["submission_id", "assignment_id"],
            ["submissions.id", "submissions.assignment_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("ai_score IS NULL OR ai_score >= 0", name="ai_score_nonneg"),
        CheckConstraint("final_score IS NULL OR final_score >= 0", name="final_score_nonneg"),
        Index("submission_scores_criterion_idx", "criterion_id"),
    )

    submission_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True)
    assignment_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, nullable=False)
    criterion_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("assignment_criteria.id", ondelete="CASCADE"), primary_key=True
    )
    ai_score: Mapped[Decimal | None] = mapped_column(sa.Numeric(6, 2))
    ai_justification: Mapped[str | None] = mapped_column(sa.Text)
    final_score: Mapped[Decimal | None] = mapped_column(sa.Numeric(6, 2))
    comment: Mapped[str | None] = mapped_column(sa.Text)
