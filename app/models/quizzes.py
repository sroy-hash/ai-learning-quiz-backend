"""Quiz models matching ``01_schema.sql`` v2 (single organisation: Nisum)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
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
from app.models.content import EMBEDDING_DIM

DIFFICULTIES = ("easy", "medium", "hard")
QUIZ_STATUSES = ("draft", "published", "archived")
QUESTION_TYPES = ("mcq", "fill_blank")
ATTEMPT_STATUSES = ("in_progress", "submitted")


class Quiz(Base):
    __tablename__ = "quizzes"
    __table_args__ = (
        UniqueConstraint("id", "course_id", name="uq_quizzes_id_course_id"),
        CheckConstraint("length(btrim(title)) > 0", name="title_nonempty"),
        CheckConstraint(in_list("difficulty", DIFFICULTIES), name="difficulty_values"),
        CheckConstraint(in_list("status", QUIZ_STATUSES), name="status_values"),
        CheckConstraint("time_limit_minutes IS NULL OR time_limit_minutes > 0", name="time_limit_positive"),
        CheckConstraint("status = 'draft' OR published_at IS NOT NULL", name="published_has_time"),
        Index("quizzes_course_status_idx", "course_id", "status"),
        Index("quizzes_created_by_idx", "created_by"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    course_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(sa.Text, nullable=False)
    description: Mapped[str | None] = mapped_column(sa.Text)
    difficulty: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="medium")
    status: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="draft")
    time_limit_minutes: Mapped[int | None] = mapped_column(sa.Integer)
    due_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (
        UniqueConstraint("id", "quiz_id", name="uq_questions_id_quiz_id"),
        UniqueConstraint(
            "quiz_id",
            "position",
            name="uq_questions_quiz_id_position",
            deferrable=True,
            initially="DEFERRED",
        ),
        ForeignKeyConstraint(["quiz_id", "course_id"], ["quizzes.id", "quizzes.course_id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["topic_id", "course_id"], ["topics.id", "topics.course_id"]),
        CheckConstraint("position >= 1", name="position_positive"),
        CheckConstraint(in_list("type", QUESTION_TYPES), name="type_values"),
        CheckConstraint("length(btrim(text)) > 0", name="text_nonempty"),
        CheckConstraint(in_list("difficulty", DIFFICULTIES), name="difficulty_values"),
        CheckConstraint("points > 0", name="points_positive"),
        CheckConstraint(
            "(type = 'mcq' AND options IS NOT NULL AND jsonb_typeof(options) = 'array' "
            "AND jsonb_array_length(options) = 4 AND correct_index BETWEEN 0 AND 3 "
            "AND accepted_answers IS NULL) "
            "OR (type = 'fill_blank' AND accepted_answers IS NOT NULL "
            "AND jsonb_typeof(accepted_answers) = 'array' AND jsonb_array_length(accepted_answers) >= 1 "
            "AND options IS NULL AND correct_index IS NULL)",
            name="shape",
        ),
        Index("questions_topic_idx", "topic_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    quiz_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, nullable=False)
    course_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, nullable=False)
    topic_id: Mapped[uuid.UUID | None] = mapped_column(sa.Uuid)
    position: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    type: Mapped[str] = mapped_column(sa.Text, nullable=False)
    text: Mapped[str] = mapped_column(sa.Text, nullable=False)
    options: Mapped[list[str] | None] = mapped_column(JSONB(none_as_null=True))
    correct_index: Mapped[int | None] = mapped_column(sa.Integer)
    accepted_answers: Mapped[list[str] | None] = mapped_column(JSONB(none_as_null=True))
    explanation: Mapped[str | None] = mapped_column(sa.Text)
    difficulty: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="medium")
    points: Mapped[Decimal] = mapped_column(sa.Numeric(5, 2), nullable=False, server_default=sa.text("1"))
    embedding = mapped_column(Vector(EMBEDDING_DIM))
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class QuestionSource(Base):
    __tablename__ = "question_sources"
    __table_args__ = (Index("question_sources_chunk_idx", "chunk_id"),)

    question_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True
    )
    chunk_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("document_chunks.id", ondelete="CASCADE"), primary_key=True
    )


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (
        UniqueConstraint("id", "quiz_id", name="uq_attempts_id_quiz_id"),
        UniqueConstraint("quiz_id", "user_id", name="uq_attempts_quiz_id_user_id"),
        CheckConstraint(in_list("status", ATTEMPT_STATUSES), name="status_values"),
        CheckConstraint("jsonb_typeof(question_order) = 'array'", name="question_order_array"),
        CheckConstraint("score IS NULL OR score >= 0", name="score_nonneg"),
        CheckConstraint("max_score IS NULL OR max_score >= 0", name="max_score_nonneg"),
        CheckConstraint("score IS NULL OR max_score IS NULL OR score <= max_score", name="score_le_max"),
        CheckConstraint(
            "status = 'in_progress' OR (submitted_at IS NOT NULL AND score IS NOT NULL AND max_score IS NOT NULL)",
            name="submitted_complete",
        ),
        Index("attempts_user_idx", "user_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    quiz_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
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
        ForeignKeyConstraint(["attempt_id", "quiz_id"], ["attempts.id", "attempts.quiz_id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["question_id", "quiz_id"], ["questions.id", "questions.quiz_id"], ondelete="CASCADE"),
        CheckConstraint("points_awarded IS NULL OR points_awarded >= 0", name="points_nonneg"),
        Index("attempt_answers_question_idx", "question_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    attempt_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, nullable=False)
    question_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, nullable=False)
    quiz_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, nullable=False)
    answer: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    is_correct: Mapped[bool | None] = mapped_column(sa.Boolean)
    points_awarded: Mapped[Decimal | None] = mapped_column(sa.Numeric(5, 2))
    answered_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = updated_at_col()
