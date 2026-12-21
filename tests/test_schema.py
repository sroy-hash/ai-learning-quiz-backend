"""Schema tests aligned to ``01_schema.sql`` v2 (single organisation: Nisum).

Metadata tests need no database; DB tests run only when PostgreSQL is reachable at DATABASE_URL.
"""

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

EXPECTED_TABLES = {
    "users",
    "invitations",
    "refresh_tokens",
    "courses",
    "topics",
    "enrollments",
    "documents",
    "document_chunks",
    "quizzes",
    "questions",
    "question_sources",
    "attempts",
    "attempt_answers",
    "assignments",
    "assignment_criteria",
    "submissions",
    "submission_scores",
    "tutor_conversations",
    "tutor_messages",
    "tutor_message_citations",
    "ai_jobs",
    "usage_events",
    "eval_cases",
    "evaluation_runs",
    "evaluation_results",
}


def test_metadata_has_the_v2_single_org_schema_tables() -> None:
    actual = set(Base.metadata.tables.keys())
    assert actual == EXPECTED_TABLES


def test_no_org_tables_or_org_id_columns_in_v2_schema() -> None:
    assert "organizations" not in Base.metadata.tables
    assert "memberships" not in Base.metadata.tables
    with_org_id = [t.name for t in Base.metadata.tables.values() if "org_id" in t.c]
    assert with_org_id == []


def test_embedding_columns_are_1536_dimensions() -> None:
    assert Base.metadata.tables["document_chunks"].c.embedding.type.dim == 1536  # type: ignore[attr-defined]
    assert Base.metadata.tables["questions"].c.embedding.type.dim == 1536  # type: ignore[attr-defined]


def test_normalized_junction_and_citation_tables_exist() -> None:
    assert {"question_id", "chunk_id"} <= set(Base.metadata.tables["question_sources"].c.keys())
    assert {"assignment_id", "name", "max_marks"} <= set(Base.metadata.tables["assignment_criteria"].c.keys())
    assert {"submission_id", "criterion_id", "ai_score", "final_score"} <= set(
        Base.metadata.tables["submission_scores"].c.keys()
    )
    assert {"message_id", "rank", "chunk_id", "snippet"} <= set(
        Base.metadata.tables["tutor_message_citations"].c.keys()
    )
    assert {"grounded", "guardrail_flags"} <= set(Base.metadata.tables["tutor_messages"].c.keys())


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
    except OSError as exc:
        pytest.skip(f"database not available: {exc}")


async def _seed(conn: AsyncConnection) -> dict[str, uuid.UUID]:
    user = (
        await conn.execute(
            text(
                "INSERT INTO users (email, password_hash, full_name, role)"
                " VALUES ('a@x.io','h','A','trainer') RETURNING id"
            )
        )
    ).scalar_one()
    course = (
        await conn.execute(
            text("INSERT INTO courses (title, created_by) VALUES ('C',:u) RETURNING id"),
            {"u": user},
        )
    ).scalar_one()
    return {"user": user, "course": course}


def test_email_must_be_lower_case() -> None:
    async def body(conn: AsyncConnection) -> None:
        with pytest.raises(IntegrityError):
            await conn.execute(text("INSERT INTO users (email, password_hash, full_name) VALUES ('A@X.io','h','A')"))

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
                text("INSERT INTO questions (quiz_id, course_id, position, type, text) VALUES (:q,:c,1,'mcq','Stem')"),
                {"q": quiz, "c": ids["course"]},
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
                    " VALUES (:c,'f.pdf','application/pdf',1,'/data/x','abc123',:u) RETURNING id"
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
        await conn.execute(text("INSERT INTO ai_jobs (type, payload) VALUES ('evaluation','{}')"))
        await conn.execute(text("INSERT INTO usage_events (kind, model) VALUES ('assignment_generation','m')"))

    _db(body)
