import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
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


class Quiz(Base):
    __tablename__ = "quizzes"

    __table_args__ = (
        UniqueConstraint("id", "course_id", name="quizzes_id_course_id_key"),
        CheckConstraint(
            "difficulty IN ('easy', 'medium', 'hard')",
            name="quizzes_difficulty_check",
        ),
        CheckConstraint(
            "status IN ('draft', 'published', 'archived')",
            name="quizzes_status_check",
        ),
        CheckConstraint(
            "status = 'draft' OR published_at IS NOT NULL",
            name="quizzes_published_has_time",
        ),
        CheckConstraint(
            "time_limit_minutes IS NULL OR time_limit_minutes > 0",
            name="quizzes_time_limit_minutes_check",
        ),
        CheckConstraint(
            "length(btrim(title)) > 0",
            name="quizzes_title_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    difficulty: Mapped[str] = mapped_column(Text, nullable=False, default="medium")
    status: Mapped[str] = mapped_column(Text, nullable=False, default="draft")
    time_limit_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class Question(Base):
    __tablename__ = "questions"

    __table_args__ = (
        UniqueConstraint("id", "quiz_id", name="questions_id_quiz_id_key"),
        CheckConstraint("type IN ('mcq', 'fill_blank')", name="questions_type_check"),
        CheckConstraint("difficulty IN ('easy', 'medium', 'hard')", name="questions_difficulty_check"),
        CheckConstraint("points > 0", name="questions_points_check"),
        CheckConstraint('"position" >= 1', name="questions_position_check"),
        CheckConstraint("length(btrim(text)) > 0", name="questions_text_check"),
    )

    # Note: pgvector `embedding` column exists in Postgres and is nullable.
    # Omitted here because pgvector Python driver is not installed in venv.
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    quiz_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    course_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    topic_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    type: Mapped[str] = mapped_column(Text, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list | None] = mapped_column(JSONB(none_as_null=True), nullable=True)
    correct_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    accepted_answers: Mapped[list | None] = mapped_column(JSONB(none_as_null=True), nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    difficulty: Mapped[str] = mapped_column(Text, nullable=False, default="medium")
    points: Mapped[Decimal] = mapped_column(Numeric, nullable=False, default=Decimal("1"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class QuestionSource(Base):
    __tablename__ = "question_sources"

    question_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    chunk_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
