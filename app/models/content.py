"""Content models matching ``01_schema.sql`` v2 (single organisation: Nisum)."""

import uuid
from datetime import datetime

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    Computed,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at_col, in_list, updated_at_col, uuid_pk

COURSE_STATUSES = ("active", "archived")
DOCUMENT_STATUSES = ("uploaded", "processing", "ready", "failed")
EMBEDDING_DIM = 1536
TSV_CONFIG = "english"


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint("length(btrim(title)) > 0", name="title_nonempty"),
        CheckConstraint(in_list("status", COURSE_STATUSES), name="status_values"),
        Index("courses_created_by_idx", "created_by"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    title: Mapped[str] = mapped_column(sa.Text, nullable=False)
    description: Mapped[str | None] = mapped_column(sa.Text)
    status: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="active")
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class Topic(Base):
    __tablename__ = "topics"
    __table_args__ = (
        CheckConstraint("length(btrim(title)) > 0", name="title_nonempty"),
        CheckConstraint("position >= 1", name="position_positive"),
        UniqueConstraint("id", "course_id", name="uq_topics_id_course_id"),
        UniqueConstraint(
            "course_id",
            "position",
            name="uq_topics_course_id_position",
            deferrable=True,
            initially="DEFERRED",
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    course_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(sa.Text, nullable=False)
    position: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("course_id", "user_id", name="uq_enrollments_course_id_user_id"),
        Index("enrollments_user_idx", "user_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    course_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    enrolled_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    enrolled_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("id", "course_id", name="documents_id_course_id_key"),
        UniqueConstraint("course_id", "content_hash", name="documents_course_id_content_hash_key"),
        UniqueConstraint("storage_path", name="documents_storage_path_key"),
        ForeignKeyConstraint(["topic_id", "course_id"], ["topics.id", "topics.course_id"]),
        CheckConstraint("size_bytes > 0 AND size_bytes <= 26214400", name="size_bytes_check"),
        CheckConstraint("page_count IS NULL OR page_count >= 0", name="page_count_check"),
        CheckConstraint("chunk_count >= 0", name="chunk_count_check"),
        CheckConstraint(in_list("status", DOCUMENT_STATUSES), name="status_values"),
        CheckConstraint("status <> 'failed' OR error_message IS NOT NULL", name="failed_has_error"),
        Index("documents_course_status_idx", "course_id", "status"),
        Index("documents_topic_idx", "topic_id"),
        Index("documents_uploaded_by_idx", "uploaded_by"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    course_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(sa.Uuid)
    filename: Mapped[str] = mapped_column(sa.Text, nullable=False)
    mime_type: Mapped[str] = mapped_column(sa.Text, nullable=False)
    size_bytes: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    storage_path: Mapped[str] = mapped_column(sa.Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(sa.Text, nullable=False)
    status: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="uploaded")
    error_message: Mapped[str | None] = mapped_column(sa.Text)
    page_count: Mapped[int | None] = mapped_column(sa.Integer)
    chunk_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, server_default=text("0"))
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_document_chunks_document_id_chunk_index"),
        UniqueConstraint("id", "course_id", name="uq_document_chunks_id_course_id"),
        ForeignKeyConstraint(
            ["document_id", "course_id"],
            ["documents.id", "documents.course_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("chunk_index >= 0", name="chunk_index_nonneg"),
        CheckConstraint("page_number IS NULL OR page_number >= 1", name="page_number_positive"),
        CheckConstraint("length(content) > 0", name="content_nonempty"),
        CheckConstraint("token_count > 0", name="token_count_positive"),
        Index("document_chunks_course_idx", "course_id"),
        Index("document_chunks_tsv_idx", "tsv", postgresql_using="gin"),
        Index(
            "document_chunks_vec_idx",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    document_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, nullable=False)
    course_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, nullable=False)
    chunk_index: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    page_number: Mapped[int | None] = mapped_column(sa.Integer)
    heading: Mapped[str | None] = mapped_column(sa.Text)
    content: Mapped[str] = mapped_column(sa.Text, nullable=False)
    token_count: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    embedding = mapped_column(Vector(EMBEDDING_DIM), nullable=False)
    tsv = mapped_column(TSVECTOR, Computed(f"to_tsvector('{TSV_CONFIG}', content)", persisted=True))
    created_at: Mapped[datetime] = created_at_col()
