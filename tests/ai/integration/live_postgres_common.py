"""Shared safety guards, fixture helpers, and state chaining for live PostgreSQL scripts.

All scripts in this group are strictly opt-in and must be executed against an
isolated local test/live database (never staging or production).

Required environment variables:
  RUN_LIVE_POSTGRES_TESTS=1
  DATABASE_URL=postgresql+asyncpg://.../<db_ending_in_test_or_live>
  JWT_SECRET=<at-least-32-chars-random-secret>
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.security import create_access_token
from app.models.accounts import User
from app.models.content import Document, DocumentChunk
from app.models.platform import AiJob
from app.repositories import jobs as job_repo
from app.services.job_handlers import build_default_handlers
from app.worker import process_job

_BLOCKED_DB_KEYWORDS = ("prod", "production", "staging", "supabase", "neon", "rds")
_BLOCKED_HOST_SUFFIXES = (
    ".supabase.co",
    ".supabase.com",
    ".amazonaws.com",
    ".azure.com",
    ".googleapis.com",
)
_ALLOWED_DB_SUFFIXES = ("_live", "_test")

LIVE_MATERIAL_FILENAME = "python_basics.md"
LIVE_MATERIAL_CONTENT = """# Python Basics

The def keyword defines functions.
The return keyword sends values back from functions.
Lists are mutable sequences enclosed in square brackets.
Tuples are immutable sequences.
Dictionaries store key-value pairs.
The try and except keywords handle exceptions.
The import keyword loads modules.
"""


@dataclass
class LiveFixtureState:
    """Serialized IDs passed between sequential live workflow scripts."""

    trainer_id: str | None = None
    learner_id: str | None = None
    course_id: str | None = None
    topic_id: str | None = None
    document_id: str | None = None
    quiz_id: str | None = None
    attempt_id: str | None = None
    assignment_id: str | None = None
    submission_id: str | None = None

    @classmethod
    def load(cls, path: Path | None) -> "LiveFixtureState":
        if path is None or not path.exists():
            return cls()
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(**{k: data.get(k) for k in cls.__dataclass_fields__})

    def save(self, path: Path | None) -> None:
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8")


def state_path_from_env() -> Path | None:
    raw = os.environ.get("LIVE_PG_STATE_FILE", "").strip()
    return Path(raw) if raw else None


def require_live_postgres_opt_in() -> None:
    if os.environ.get("RUN_LIVE_POSTGRES_TESTS") != "1":
        raise SystemExit(
            "Refusing to run live PostgreSQL workflow script without explicit opt-in.\n"
            "Set RUN_LIVE_POSTGRES_TESTS=1 along with an isolated DATABASE_URL and JWT_SECRET."
        )


def validate_isolated_database_url(database_url: str) -> str:
    url = (database_url or "").strip()
    if not url:
        raise SystemExit("DATABASE_URL must be set for live PostgreSQL scripts.")

    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    db_name = (parsed.path or "").lstrip("/").lower()

    if any(host.endswith(suffix) for suffix in _BLOCKED_HOST_SUFFIXES):
        raise SystemExit(
            f"Refusing to run live PostgreSQL script against remote/managed host: {host!r}."
        )
    if any(keyword in host for keyword in _BLOCKED_DB_KEYWORDS):
        raise SystemExit(
            f"Refusing to run live PostgreSQL script against non-isolated host: {host!r}."
        )
    if any(keyword in db_name for keyword in _BLOCKED_DB_KEYWORDS):
        raise SystemExit(
            f"Refusing to run live PostgreSQL script against non-isolated database: {db_name!r}."
        )
    if not db_name.endswith(_ALLOWED_DB_SUFFIXES):
        raise SystemExit(
            f"Database name {db_name!r} must end with one of {_ALLOWED_DB_SUFFIXES} "
            "to prevent accidental execution against a shared or production database."
        )
    return url


def require_jwt_secret() -> str:
    secret = os.environ.get("JWT_SECRET", "").strip()
    if len(secret) < 32:
        raise SystemExit(
            "JWT_SECRET environment variable must be set and at least 32 characters long."
        )
    return secret


def prepare_runtime() -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    """Validate opt-in flags, database URL, and JWT secret, then return engine & sessionmaker."""
    require_live_postgres_opt_in()
    require_jwt_secret()
    db_url = validate_isolated_database_url(os.environ.get("DATABASE_URL", ""))
    engine = create_async_engine(db_url, poolclass=NullPool)
    return engine, async_sessionmaker(engine, expire_on_commit=False)


async def create_synthetic_user(
    sf: async_sessionmaker[AsyncSession],
    role: str,
    full_name: str,
) -> UUID:
    user_id = uuid4()
    async with sf() as session:
        session.add(
            User(
                id=user_id,
                email=f"live-{role}-{user_id.hex}@example.com",
                password_hash=f"!unusable-synthetic-{uuid4().hex}",
                full_name=full_name,
                role=role,
            )
        )
        await session.commit()
    return user_id


def bearer_headers(user_id: UUID, role: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id, role)}"}


async def claim_and_run_job(
    sf: async_sessionmaker[AsyncSession],
    expected_type: str,
    worker_id: str,
) -> AiJob:
    async with sf() as session:
        job = await job_repo.claim_next_job(session, worker_id=worker_id)
        assert job is not None, f"Expected a queued {expected_type!r} job, found none."
        assert job.type == expected_type, (
            f"Expected job type {expected_type!r}, got {job.type!r}."
        )
        await session.commit()

    await process_job(
        job.id,
        job.type,
        dict(job.payload),
        job.created_by,
        session_factory=sf,
        handlers=build_default_handlers(session_factory=sf),
    )

    async with sf() as session:
        completed = await session.get(AiJob, job.id)
        assert completed is not None
        assert completed.status == "succeeded", (
            f"Job {job.id} ({expected_type}) failed with status={completed.status!r}: "
            f"{completed.error}"
        )
        return completed


async def ensure_course_and_document(
    sf: async_sessionmaker[AsyncSession],
    client: Any,
    state: LiveFixtureState,
) -> tuple[UUID, UUID, UUID, UUID]:
    """Return (trainer_id, course_id, topic_id, document_id), bootstrapping if absent."""
    if state.trainer_id and state.course_id and state.topic_id and state.document_id:
        async with sf() as session:
            doc = await session.get(Document, UUID(state.document_id))
            if doc is not None and doc.status == "ready":
                return (
                    UUID(state.trainer_id),
                    UUID(state.course_id),
                    UUID(state.topic_id),
                    UUID(state.document_id),
                )

    trainer_id = await create_synthetic_user(sf, "trainer", "Live Test Trainer")
    headers = bearer_headers(trainer_id, "trainer")

    resp = client.post(
        "/api/v1/courses",
        json={"title": f"Live Python Course {uuid4().hex[:6]}"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    course_id = UUID(resp.json()["id"])

    resp = client.post(
        f"/api/v1/courses/{course_id}/topics",
        json={"title": "Python Basics"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    topic_id = UUID(resp.json()["id"])

    resp = client.post(
        f"/api/v1/courses/{course_id}/documents",
        files={"file": (LIVE_MATERIAL_FILENAME, LIVE_MATERIAL_CONTENT.encode("utf-8"))},
        data={"topic_id": str(topic_id)},
        headers=headers,
    )
    assert resp.status_code == 202, resp.text
    document_id = UUID(resp.json()["document"]["id"])

    await claim_and_run_job(sf, "ingest", "live-bootstrap-ingestion")

    async with sf() as session:
        doc = await session.get(Document, document_id)
        assert doc is not None and doc.status == "ready", getattr(doc, "error_message", None)

    state.trainer_id = str(trainer_id)
    state.course_id = str(course_id)
    state.topic_id = str(topic_id)
    state.document_id = str(document_id)
    return trainer_id, course_id, topic_id, document_id


async def ensure_enrolled_learner(
    sf: async_sessionmaker[AsyncSession],
    client: Any,
    state: LiveFixtureState,
    course_id: UUID,
    trainer_id: UUID,
) -> UUID:
    if state.learner_id:
        return UUID(state.learner_id)

    learner_id = await create_synthetic_user(sf, "learner", "Live Test Learner")
    resp = client.post(
        f"/api/v1/courses/{course_id}/enrollments",
        json={"user_ids": [str(learner_id)]},
        headers=bearer_headers(trainer_id, "trainer"),
    )
    assert resp.status_code == 201, resp.text
    state.learner_id = str(learner_id)
    return learner_id
