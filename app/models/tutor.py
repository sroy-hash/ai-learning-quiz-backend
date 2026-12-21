"""Tutor models matching ``01_schema.sql`` v2 (single organisation: Nisum)."""

import uuid
from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy import CheckConstraint, ForeignKey, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at_col, in_list, updated_at_col, uuid_pk

MESSAGE_ROLES = ("user", "assistant")


class TutorConversation(Base):
    __tablename__ = "tutor_conversations"
    __table_args__ = (
        Index("tutor_conversations_user_course_idx", "user_id", "course_id", sa.desc("updated_at")),
        Index("tutor_conversations_course_idx", "course_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    course_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="New conversation")
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class TutorMessage(Base):
    __tablename__ = "tutor_messages"
    __table_args__ = (
        CheckConstraint(in_list("role", MESSAGE_ROLES), name="role_values"),
        CheckConstraint("input_tokens IS NULL OR input_tokens >= 0", name="input_tokens_nonneg"),
        CheckConstraint("output_tokens IS NULL OR output_tokens >= 0", name="output_tokens_nonneg"),
        Index("tutor_messages_conversation_idx", "conversation_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("tutor_conversations.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(sa.Text, nullable=False)
    content: Mapped[str] = mapped_column(sa.Text, nullable=False)
    grounded: Mapped[bool | None] = mapped_column(sa.Boolean)
    guardrail_flags: Mapped[list[Any] | None] = mapped_column(JSONB)
    input_tokens: Mapped[int | None] = mapped_column(sa.Integer)
    output_tokens: Mapped[int | None] = mapped_column(sa.Integer)
    created_at: Mapped[datetime] = created_at_col()


class TutorMessageCitation(Base):
    __tablename__ = "tutor_message_citations"
    __table_args__ = (
        CheckConstraint("rank >= 1", name="rank_positive"),
        Index("tutor_message_citations_chunk_idx", "chunk_id"),
    )

    message_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("tutor_messages.id", ondelete="CASCADE"), primary_key=True
    )
    rank: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("document_chunks.id", ondelete="SET NULL")
    )
    snippet: Mapped[str] = mapped_column(sa.Text, nullable=False)
