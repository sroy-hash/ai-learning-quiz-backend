"""Assignments group: assignments, submissions (Database Schema)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at_col, in_list, org_id_col, uuid_pk

ASSIGNMENT_STATUSES = ("draft", "published", "archived")
SUBMISSION_STATUSES = ("submitted", "ai_graded", "graded")


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (CheckConstraint(in_list("status", ASSIGNMENT_STATUSES), name="status_values"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    org_id: Mapped[uuid.UUID] = org_id_col()
    course_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(sa.Text, nullable=False)
    instructions: Mapped[str] = mapped_column(sa.Text, nullable=False)
    tasks: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    marking_guide: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)  # never sent to learners
    total_marks: Mapped[Decimal] = mapped_column(sa.Numeric(6, 2), nullable=False)
    status: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="draft")
    due_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    created_by: Mapped[uuid.UUID] = mapped_column(sa.Uuid, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = created_at_col()


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        UniqueConstraint("assignment_id", "user_id", name="uq_submissions_assignment_id_user_id"),
        CheckConstraint(in_list("status", SUBMISSION_STATUSES), name="status_values"),
        CheckConstraint("text_answer IS NOT NULL OR file_path IS NOT NULL", name="has_answer"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    org_id: Mapped[uuid.UUID] = org_id_col()
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, ForeignKey("users.id"), nullable=False)
    text_answer: Mapped[str | None] = mapped_column(sa.Text)
    file_path: Mapped[str | None] = mapped_column(sa.Text)
    is_late: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, server_default=text("false"))
    status: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="submitted")
    ai_grade: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    final_marks: Mapped[Decimal | None] = mapped_column(sa.Numeric(6, 2))
    feedback: Mapped[str | None] = mapped_column(sa.Text)
    graded_by: Mapped[uuid.UUID | None] = mapped_column(sa.Uuid, ForeignKey("users.id"))
    submitted_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    graded_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
