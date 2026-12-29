"""Seed data for the B2 API tests. Needs `alembic upgrade head` on DATABASE_URL; skipped otherwise."""

import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core import rate_limit
from app.core.config import settings
from app.core.security import create_access_token
from app.main import app


def _run(statements: list[tuple[str, dict]]) -> None:
    async def go() -> None:
        engine = create_async_engine(settings.database_url, poolclass=NullPool)
        try:
            async with engine.begin() as conn:
                for sql, params in statements:
                    await conn.execute(text(sql), params)
        finally:
            await engine.dispose()

    asyncio.run(go())


_created_users: list[uuid.UUID] = []
_created_courses: list[uuid.UUID] = []


def make_org() -> dict:
    """Create a trainer and two learners in the single-org v2 schema; return ids and auth headers."""
    rows: list[tuple[str, dict]] = []
    out: dict = {}
    user_ids: list[uuid.UUID] = []
    for name, role in (("trainer", "trainer"), ("learner", "learner"), ("learner2", "learner")):
        uid = uuid.uuid4()
        user_ids.append(uid)
        rows.append(
            (
                "INSERT INTO users (id, email, password_hash, full_name, role) VALUES (:i, :e, 'x', 'T', :r)",
                {"i": uid, "e": f"{uid.hex}@example.com", "r": role},
            )
        )
        out[f"{name}_id"] = uid
        out[name] = {"Authorization": f"Bearer {create_access_token(uid, role)}"}
    try:
        _run(rows)
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"No migrated database: {exc.__class__.__name__}")
    _created_users.extend(user_ids)
    return out


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    rate_limit._requests.clear()
    from app.core.database import engine

    asyncio.run(engine.dispose(close=False))  # an earlier test may have left connections of its own event loop
    with TestClient(app, client=("127.0.0.1", 50000)) as c:  # sign-ins store the address
        yield c
    asyncio.run(engine.dispose(close=False))  # each TestClient has its own event loop
    # Delete courses first so ON DELETE CASCADE removes enrollments/attempts/quizzes
    # before deleting users (which have ON DELETE RESTRICT FKs).
    if _created_courses:
        # Topic links block a raw course delete (the API clears them itself), so clear them first.
        course_stmts = [
            (sql, {"i": cid})
            for cid in _created_courses
            for sql in (
                "UPDATE questions SET topic_id = NULL WHERE course_id = :i",
                "UPDATE documents SET topic_id = NULL WHERE course_id = :i",
                "DELETE FROM courses WHERE id = :i",
            )
        ]
        _created_courses.clear()
        _run(course_stmts)
    if _created_users:
        user_stmts = [("DELETE FROM users WHERE id = :i", {"i": uid}) for uid in _created_users]
        _created_users.clear()
        _run(user_stmts)


def make_course(client: TestClient, ctx: dict, enroll: bool = True) -> str:
    title = f"Python {uuid.uuid4().hex[:8]}"
    resp = client.post("/api/v1/courses", json={"title": title}, headers=ctx["trainer"])
    assert resp.status_code == 201, resp.text
    cid = resp.json()["id"]
    _created_courses.append(uuid.UUID(cid))
    if enroll:
        body = {"user_ids": [str(ctx["learner_id"])]}
        assert client.post(f"/api/v1/courses/{cid}/enrollments", json=body, headers=ctx["trainer"]).status_code == 201
    return cid


def make_quiz(course_id: str, ctx: dict) -> str:
    """Stands in for the AI quiz_generation job, which creates the draft quiz."""
    quiz = uuid.uuid4()
    _run(
        [
            (
                "INSERT INTO quizzes (id, course_id, title, created_by) VALUES (:i, :c, 'Q', :u)",
                {"i": quiz, "c": course_id, "u": ctx["trainer_id"]},
            )
        ]
    )
    return str(quiz)
