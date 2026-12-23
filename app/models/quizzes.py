"""Quizzes group: quizzes, questions, attempts, attempt_answers (aligned to Supabase schema)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at_col, in_list, updated_at_col, uuid_pk
from app.models.content import EMBEDDING_DIM

DIFFICULTIES = ("easy", "medium", "hard")
QUIZ_STATUSES = ("draft", "published", "archived")
QUESTION_TYPES = ("mcq", "fill_blank")
ATTEMPT_STATUSES = ("in_progress", "submitted")


class Quiz(Base):
    __tablename__ = "quizzes"
    __table_args__ = (
        CheckConstraint(in_list("difficulty", DIFFICULTIES), name="difficulty_values"),
        CheckConstraint(in_list("status", QUIZ_STATUSES), name="status_values"),
        Index("ix_quizzes_course_id_status", "course_id", "status"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    course_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(sa.Text, nullable=False)
    description: Mapped[str | None] = mapped_column(sa.Text)
    difficulty: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="medium")
    status: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="draft")
    time_limit_minutes: Mapped[int | None] = mapped_column(sa.Integer)
    due_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    created_by: Mapped[uuid.UUID] = mapped_column(sa.Uuid, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (
        CheckConstraint(in_list("type", QUESTION_TYPES), name="type_values"),
        CheckConstraint(
            "(type = 'mcq' AND options IS NOT NULL AND correct_index BETWEEN 0 AND 3)"
            " OR (type = 'fill_blank' AND accepted_answers IS NOT NULL)",
            name="shape_matches_type",
        ),
        Index("ix_questions_quiz_id_position", "quiz_id", "position"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    quiz_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False)
    course_id: Mapped[uuid.UUID | None] = mapped_column(sa.Uuid, ForeignKey("courses.id", ondelete="CASCADE"))
    topic_id: Mapped[uuid.UUID | None] = mapped_column(sa.Uuid, ForeignKey("topics.id", ondelete="SET NULL"))
    position: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    type: Mapped[str] = mapped_column(sa.Text, nullable=False)
    text: Mapped[str] = mapped_column(sa.Text, nullable=False)
    options: Mapped[list[str] | None] = mapped_column(JSONB)
    correct_index: Mapped[int | None] = mapped_column(sa.Integer)
    accepted_answers: Mapped[list[str] | None] = mapped_column(JSONB)
    explanation: Mapped[str | None] = mapped_column(sa.Text)
    difficulty: Mapped[str | None] = mapped_column(sa.Text)
    points: Mapped[Decimal] = mapped_column(sa.Numeric(5, 2), nullable=False, server_default=sa.text("1"))
    embedding = mapped_column(Vector(EMBEDDING_DIM))
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (
        UniqueConstraint("quiz_id", "user_id", name="uq_attempts_quiz_id_user_id"),
        CheckConstraint(in_list("status", ATTEMPT_STATUSES), name="status_values"),
        Index("ix_attempts_user_id", "user_id"),
        Index("ix_attempts_quiz_id", "quiz_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    quiz_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="in_progress")
    question_order: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    expires_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    score: Mapped[Decimal | None] = mapped_column(sa.Numeric(6, 2))
    max_score: Mapped[Decimal | None] = mapped_column(sa.Numeric(6, 2))


class AttemptAnswer(Base):
    __tablename__ = "attempt_answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uq_attempt_answers_attempt_id_question_id"),
        Index("ix_attempt_answers_question_id", "question_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    attempt_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("attempts.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    quiz_id: Mapped[uuid.UUID | None] = mapped_column(sa.Uuid, ForeignKey("quizzes.id", ondelete="CASCADE"))
    answer: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    is_correct: Mapped[bool | None] = mapped_column(sa.Boolean)
    points_awarded: Mapped[Decimal | None] = mapped_column(sa.Numeric(5, 2))
    answered_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    updated_at: Mapped[datetime] = updated_at_col()
