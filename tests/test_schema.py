"""Schema tests aligned to the course-scoped Supabase PostgreSQL schema."""

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.core.config import settings
from app.models import Base

COURSE_SCOPED_TABLES = {
    "topics",
    "enrollments",
    "documents",
    "document_chunks",
    "quizzes",
    "assignments",
    "tutor_conversations",
    "eval_cases",
}


def test_metadata_has_expected_schema_tables() -> None:
    assert len(Base.metadata.tables) == 21
    assert {"courses", "documents", "document_chunks", "ai_jobs", "users", "quizzes"}.issubset(
        Base.metadata.tables.keys()
    )


def test_course_scoped_tables_have_course_id() -> None:
    missing = [name for name in COURSE_SCOPED_TABLES if "course_id" not in Base.metadata.tables[name].c]
    assert missing == []


def test_embedding_columns_are_1536_dimensions() -> None:
    assert Base.metadata.tables["document_chunks"].c.embedding.type.dim == 1536  # type: ignore[attr-defined]
    assert Base.metadata.tables["questions"].c.embedding.type.dim == 1536  # type: ignore[attr-defined]


def _db(fn: Callable[[AsyncConnection], Awaitable[Any]]) -> Any:
    """Run fn inside a transaction that is always rolled back."""

    async def runner() -> Any:
        engine = create_async_engine(settings.database_url)
        try:
            async with engine.connect() as conn:
                trans = await conn.begin()
                try:
                    return await fn(conn)
                finally:
                    await trans.rollback()
        finally:
            await engine.dispose()

    try:
        return asyncio.run(runner())
    except OSError as exc:  # connection refused or host unreachable; real SQL errors must fail the test
        pytest.skip(f"database not available: {exc}")


async def _seed(conn: AsyncConnection) -> dict[str, uuid.UUID]:
    email = f"schema-{uuid.uuid4().hex[:8]}@x.io"
    user = (
        await conn.execute(
            text(
                "INSERT INTO users (email, password_hash, full_name, role) "
                "VALUES (:e,'h','A','trainer') RETURNING id"
            ),
            {"e": email},
        )
    ).scalar_one()
    course = (
        await conn.execute(
            text("INSERT INTO courses (title, created_by) VALUES ('C',:u) RETURNING id"),
            {"u": user},
        )
    ).scalar_one()
    return {"user": user, "course": course}


def test_deleting_a_course_cascades_to_documents_and_chunks() -> None:
    async def body(conn: AsyncConnection) -> None:
        ids = await _seed(conn)
        doc = (
            await conn.execute(
                text(
                    "INSERT INTO documents (course_id, filename, mime_type, size_bytes, storage_path, content_hash, uploaded_by)"
                    " VALUES (:c,'f.pdf','application/pdf',1,'/data/x','deadbeef',:u) RETURNING id"
                ),
                {"c": ids["course"], "u": ids["user"]},
            )
        ).scalar_one()
        vector = "[" + ",".join(["0"] * 1536) + "]"
        await conn.execute(
            text(
                "INSERT INTO document_chunks (course_id, document_id, chunk_index, content, token_count, embedding)"
                " VALUES (:c,:d,0,'cascade check',2,CAST(:e AS vector))"
            ),
            {"c": ids["course"], "d": doc, "e": vector},
        )
        await conn.execute(text("DELETE FROM courses WHERE id = :c"), {"c": ids["course"]})
        docs_left = (
            await conn.execute(text("SELECT count(*) FROM documents WHERE id = :d"), {"d": doc})
        ).scalar_one()
        chunks_left = (
            await conn.execute(text("SELECT count(*) FROM document_chunks WHERE document_id = :d"), {"d": doc})
        ).scalar_one()
        assert docs_left == 0
        assert chunks_left == 0

    _db(body)


def test_email_must_be_lower_case() -> None:
    async def body(conn: AsyncConnection) -> None:
        with pytest.raises(IntegrityError):
            await conn.execute(
                text("INSERT INTO users (email, password_hash, full_name, role) VALUES ('A@X.io','h','A','learner')")
            )

    _db(body)


def test_mcq_needs_options_and_a_correct_index() -> None:
    async def body(conn: AsyncConnection) -> None:
        ids = await _seed(conn)
        quiz = (
            await conn.execute(
                text("INSERT INTO quizzes (course_id, title, created_by) VALUES (:c,'Q',:u) RETURNING id"),
                {"c": ids["course"], "u": ids["user"]},
            )
        ).scalar_one()
        with pytest.raises(IntegrityError):
            await conn.execute(
                text("INSERT INTO questions (quiz_id, position, type, text) VALUES (:q,1,'mcq','Stem')"),
                {"q": quiz},
            )

    _db(body)


def test_one_attempt_per_learner_per_quiz() -> None:
    async def body(conn: AsyncConnection) -> None:
        ids = await _seed(conn)
        quiz = (
            await conn.execute(
                text("INSERT INTO quizzes (course_id, title, created_by) VALUES (:c,'Q',:u) RETURNING id"),
                {"c": ids["course"], "u": ids["user"]},
            )
        ).scalar_one()
        sql = text("INSERT INTO attempts (quiz_id, user_id, question_order) VALUES (:q,:u,'[]')")
        args = {"q": quiz, "u": ids["user"]}
        await conn.execute(sql, args)
        with pytest.raises(IntegrityError):
            async with conn.begin_nested():
                await conn.execute(sql, args)

    _db(body)


def test_chunk_tsv_is_generated_and_evaluation_jobs_are_allowed() -> None:
    async def body(conn: AsyncConnection) -> None:
        ids = await _seed(conn)
        doc = (
            await conn.execute(
                text(
                    "INSERT INTO documents (course_id, filename, mime_type, size_bytes, storage_path, content_hash, uploaded_by)"
                    " VALUES (:c,'f.pdf','application/pdf',1,'/data/x','deadbeef',:u) RETURNING id"
                ),
                {"c": ids["course"], "u": ids["user"]},
            )
        ).scalar_one()
        vector = "[" + ",".join(["0"] * 1536) + "]"
        found = (
            await conn.execute(
                text(
                    "INSERT INTO document_chunks (course_id, document_id, chunk_index, content, token_count, embedding)"
                    " VALUES (:c,:d,0,'asyncio event loop',3,CAST(:e AS vector)) RETURNING tsv @@ to_tsquery('english','loop')"
                ),
                {"c": ids["course"], "d": doc, "e": vector},
            )
        ).scalar_one()
        assert found is True
        await conn.execute(
            text("INSERT INTO ai_jobs (course_id, type, payload) VALUES (:c,'evaluation','{}')"),
            {"c": ids["course"]},
        )
        await conn.execute(
            text("INSERT INTO usage_events (course_id, kind, model) VALUES (:c,'assignment_generation','m')"),
            {"c": ids["course"]},
        )

    _db(body)
