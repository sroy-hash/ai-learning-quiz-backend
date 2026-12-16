"""Schema tests. The metadata tests need no database; the DB tests need `alembic upgrade head` on DATABASE_URL."""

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

NO_ORG_ID = {"organizations", "users"}


def test_metadata_has_the_22_schema_tables() -> None:
    assert len(Base.metadata.tables) == 22


def test_every_tenant_table_has_org_id() -> None:
    missing = [t.name for t in Base.metadata.tables.values() if t.name not in NO_ORG_ID and "org_id" not in t.c]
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
    org = (
        await conn.execute(text("INSERT INTO organizations (name, slug) VALUES ('Acme','acme') RETURNING id"))
    ).scalar_one()
    user = (
        await conn.execute(
            text("INSERT INTO users (email, password_hash, full_name) VALUES ('a@x.io','h','A') RETURNING id")
        )
    ).scalar_one()
    course = (
        await conn.execute(
            text("INSERT INTO courses (org_id, title, created_by) VALUES (:o,'C',:u) RETURNING id"),
            {"o": org, "u": user},
        )
    ).scalar_one()
    return {"org": org, "user": user, "course": course}


def test_deleting_an_organisation_cascades_to_courses() -> None:
    async def body(conn: AsyncConnection) -> None:
        ids = await _seed(conn)
        await conn.execute(text("DELETE FROM organizations WHERE id = :o"), {"o": ids["org"]})
        left = (await conn.execute(text("SELECT count(*) FROM courses"))).scalar_one()
        assert left == 0

    _db(body)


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
                text("INSERT INTO quizzes (org_id, course_id, title, created_by) VALUES (:o,:c,'Q',:u) RETURNING id"),
                {"o": ids["org"], "c": ids["course"], "u": ids["user"]},
            )
        ).scalar_one()
        with pytest.raises(IntegrityError):
            await conn.execute(
                text("INSERT INTO questions (org_id, quiz_id, position, type, text) VALUES (:o,:q,1,'mcq','Stem')"),
                {"o": ids["org"], "q": quiz},
            )

    _db(body)


def test_one_attempt_per_learner_per_quiz() -> None:
    async def body(conn: AsyncConnection) -> None:
        ids = await _seed(conn)
        quiz = (
            await conn.execute(
                text("INSERT INTO quizzes (org_id, course_id, title, created_by) VALUES (:o,:c,'Q',:u) RETURNING id"),
                {"o": ids["org"], "c": ids["course"], "u": ids["user"]},
            )
        ).scalar_one()
        sql = text("INSERT INTO attempts (org_id, quiz_id, user_id, question_order) VALUES (:o,:q,:u,'[]')")
        args = {"o": ids["org"], "q": quiz, "u": ids["user"]}
        await conn.execute(sql, args)
        with pytest.raises(IntegrityError):
            async with conn.begin_nested():  # savepoint rolls back so the outer transaction stays usable
                await conn.execute(sql, args)

    _db(body)


def test_chunk_tsv_is_generated_and_evaluation_jobs_are_allowed() -> None:
    async def body(conn: AsyncConnection) -> None:
        ids = await _seed(conn)
        doc = (
            await conn.execute(
                text(
                    "INSERT INTO documents (org_id, course_id, filename, mime_type, size_bytes, storage_path, uploaded_by)"
                    " VALUES (:o,:c,'f.pdf','application/pdf',1,'/data/x',:u) RETURNING id"
                ),
                {"o": ids["org"], "c": ids["course"], "u": ids["user"]},
            )
        ).scalar_one()
        vector = "[" + ",".join(["0"] * 1536) + "]"
        found = (
            await conn.execute(
                text(
                    "INSERT INTO document_chunks (org_id, course_id, document_id, chunk_index, content, token_count, embedding)"
                    " VALUES (:o,:c,:d,0,'asyncio event loop',3,CAST(:e AS vector)) RETURNING tsv @@ to_tsquery('english','loop')"
                ),
                {"o": ids["org"], "c": ids["course"], "d": doc, "e": vector},
            )
        ).scalar_one()
        assert found is True
        await conn.execute(
            text("INSERT INTO ai_jobs (org_id, type, payload) VALUES (:o,'evaluation','{}')"), {"o": ids["org"]}
        )
        await conn.execute(
            text("INSERT INTO usage_events (org_id, kind, model) VALUES (:o,'assignment_generation','m')"),
            {"o": ids["org"]},
        )

    _db(body)
