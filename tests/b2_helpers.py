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


_created: list[uuid.UUID] = []


def make_org() -> dict:
    """A new organisation with a trainer and two learners; returns ids and auth headers."""
    org = uuid.uuid4()
    rows = [("INSERT INTO organizations (id, name, slug) VALUES (:i, 'T', :s)", {"i": org, "s": org.hex})]
    out: dict = {"org": org}
    for name, role in (("trainer", "trainer"), ("learner", "learner"), ("learner2", "learner")):
        uid = uuid.uuid4()
        rows.append(
            (
                "INSERT INTO users (id, email, password_hash, full_name) VALUES (:i, :e, 'x', 'T')",
                {"i": uid, "e": f"{uid.hex}@example.com"},
            )
        )
        rows.append(
            ("INSERT INTO memberships (org_id, user_id, role) VALUES (:o, :u, :r)", {"o": org, "u": uid, "r": role})
        )
        out[f"{name}_id"] = uid
        out[name] = {"Authorization": f"Bearer {create_access_token(uid, org, role)}"}
    try:
        _run(rows)
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"No migrated database: {exc.__class__.__name__}")
    _created.append(org)
    return out


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    rate_limit._requests.clear()
    with TestClient(app) as c:
        yield c
    from app.core.database import engine

    asyncio.run(engine.dispose(close=False))  # each TestClient has its own event loop
    while _created:  # leave the database as we found it; courses and content cascade
        _run([("DELETE FROM organizations WHERE id = :i", {"i": _created.pop()})])


def make_course(client: TestClient, ctx: dict, enroll: bool = True) -> str:
    cid = client.post("/api/v1/courses", json={"title": "Python"}, headers=ctx["trainer"]).json()["id"]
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
                "INSERT INTO quizzes (id, org_id, course_id, title, created_by) VALUES (:i, :o, :c, 'Q', :u)",
                {"i": quiz, "o": ctx["org"], "c": course_id, "u": ctx["trainer_id"]},
            )
        ]
    )
    return str(quiz)
