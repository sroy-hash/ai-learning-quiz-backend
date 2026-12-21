import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Assignment(Base):
    __tablename__ = "assignments"

    __table_args__ = (
        CheckConstraint("status IN ('draft', 'published', 'archived')", name="assignments_status_check"),
        CheckConstraint("length(btrim(title)) > 0", name="assignments_title_check"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    instructions: Mapped[str] = mapped_column(Text, nullable=False)
    tasks: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    model_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="draft")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class AssignmentCriterion(Base):
    __tablename__ = "assignment_criteria"

    __table_args__ = (
        CheckConstraint('"position" >= 1', name="assignment_criteria_position_check"),
        CheckConstraint("max_marks > 0", name="assignment_criteria_max_marks_check"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assignment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    max_marks: Mapped[Decimal] = mapped_column(Numeric, nullable=False)


class Submission(Base):
    __tablename__ = "submissions"

    __table_args__ = (
        UniqueConstraint("assignment_id", "user_id", name="submissions_assignment_id_user_id_key"),
        UniqueConstraint("id", "assignment_id", name="submissions_id_assignment_id_key"),
        CheckConstraint("status IN ('submitted', 'ai_graded', 'graded')", name="submissions_status_check"),
        CheckConstraint("final_marks >= 0", name="submissions_final_marks_check"),
        CheckConstraint("text_answer IS NOT NULL OR file_path IS NOT NULL", name="submissions_has_content"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assignment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    text_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_late: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="submitted")
    ai_grade: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True), nullable=True)
    final_marks: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    graded_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    graded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class SubmissionScore(Base):
    __tablename__ = "submission_scores"

    __table_args__ = (
        CheckConstraint("ai_score >= 0", name="submission_scores_ai_score_check"),
        CheckConstraint("final_score >= 0", name="submission_scores_final_score_check"),
    )

    submission_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    assignment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    criterion_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    ai_score: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    ai_justification: Mapped[str | None] = mapped_column(Text, nullable=True)
    final_score: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
