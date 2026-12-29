"""Focused regression tests for reconciliation authz, evaluation detail, and live DB allowlist."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core import rate_limit
from app.core.database import get_session
from app.core.security import create_access_token
from app.main import app
from tests.ai.integration.live_postgres_common import validate_isolated_database_url


def _make_client():
    rate_limit._requests.clear()
    session = MagicMock()
    session.commit = AsyncMock()
    session.scalar = AsyncMock(return_value=0)
    session.flush = AsyncMock()
    session.delete = AsyncMock()
    session.add = MagicMock()

    async def _override_session():
        yield session

    app.dependency_overrides[get_session] = _override_session
    return session


def _headers(user_id, role: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id, role)}"}


def test_assignment_endpoints_block_unauthorized_trainer_and_allow_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = _make_client()
    course_id = uuid4()
    owner_id = uuid4()
    other_trainer_id = uuid4()
    assignment_id = uuid4()
    submission_id = uuid4()
    criterion_id = uuid4()

    course = SimpleNamespace(id=course_id, created_by=owner_id)
    assignment = SimpleNamespace(id=assignment_id, course_id=course_id, status="draft", instructions="Do it.", tasks=[], due_at=None)
    submission = SimpleNamespace(
        id=submission_id,
        assignment_id=assignment_id,
        user_id=uuid4(),
        status="ai_graded",
        is_late=False,
        text_answer="My answer",
        file_path=None,
        submitted_at=datetime.now(UTC),
        final_marks=None,
        ai_grade=None,
        feedback=None,
        graded_by=None,
        graded_at=None,
    )
    criterion = SimpleNamespace(
        id=criterion_id,
        name="Correctness",
        max_marks=Decimal("10"),
    )

    monkeypatch.setattr("app.services.courses.repo.get_course", AsyncMock(return_value=course))
    monkeypatch.setattr("app.api.assignments.repo.get_assignment", AsyncMock(return_value=assignment))
    monkeypatch.setattr("app.api.assignments.paginate", AsyncMock(return_value=([submission], 1)))
    monkeypatch.setattr("app.api.assignments.repo.scores_by_submission", AsyncMock(return_value={}))
    monkeypatch.setattr("app.api.assignments.repo.learner_names", AsyncMock(return_value={}))
    monkeypatch.setattr("app.api.assignments.repo.get_submission", AsyncMock(return_value=submission))
    monkeypatch.setattr("app.api.assignments.repo.list_criteria", AsyncMock(return_value=[criterion]))
    monkeypatch.setattr("app.api.assignments.repo.list_submission_scores", AsyncMock(return_value=[]))

    try:
        with TestClient(app) as client:
            # Unauthorized trainer cannot publish, list submissions, or grade.
            other = _headers(other_trainer_id, "trainer")
            assert client.post(f"/api/v1/assignments/{assignment_id}/publish", headers=other).status_code == 403
            assert client.get(f"/api/v1/assignments/{assignment_id}/submissions", headers=other).status_code == 403
            assert (
                client.patch(
                    f"/api/v1/submissions/{submission_id}/grade",
                    json={"scores": [{"criterion_id": str(criterion_id), "final_score": 8}]},
                    headers=other,
                ).status_code
                == 403
            )

            # Course owner retains access.
            owner = _headers(owner_id, "trainer")
            pub = client.post(f"/api/v1/assignments/{assignment_id}/publish", headers=owner)
            assert pub.status_code == 200
            assert pub.json()["status"] == "published"

            subs = client.get(f"/api/v1/assignments/{assignment_id}/submissions", headers=owner)
            assert subs.status_code == 200
            assert subs.json()["total"] == 1

            graded = client.patch(
                f"/api/v1/submissions/{submission_id}/grade",
                json={"scores": [{"criterion_id": str(criterion_id), "final_score": 8}], "feedback": "Solid"},
                headers=owner,
            )
            assert graded.status_code == 200
            assert graded.json()["final_marks"] == 8.0
            assert session.commit.await_count >= 2
    finally:
        app.dependency_overrides.clear()


def test_document_endpoints_block_unauthorized_trainer_and_allow_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _make_client()
    course_id = uuid4()
    owner_id = uuid4()
    other_trainer_id = uuid4()
    doc_id = uuid4()
    now = datetime.now(UTC)

    course = SimpleNamespace(id=course_id, created_by=owner_id)
    doc = SimpleNamespace(
        id=doc_id,
        course_id=course_id,
        topic_id=None,
        filename="notes.md",
        mime_type="text/markdown",
        size_bytes=42,
        storage_path="/tmp/nonexistent_notes.md",
        content_hash="abc123",
        status="failed",
        page_count=1,
        chunk_count=0,
        error_message="boom",
        uploaded_by=owner_id,
        created_at=now,
    )

    monkeypatch.setattr("app.services.courses.repo.get_course", AsyncMock(return_value=course))
    monkeypatch.setattr("app.services.documents.repo.get_document", AsyncMock(return_value=doc))
    monkeypatch.setattr("app.services.documents.repo.chunk_counts", AsyncMock(return_value={doc_id: 0}))
    monkeypatch.setattr("app.services.documents.chunk_repo.delete_by_document", AsyncMock())
    monkeypatch.setattr(
        "app.services.documents.repo.enqueue",
        AsyncMock(
            return_value=SimpleNamespace(
                id=uuid4(), type="ingest", status="queued", created_at=now
            )
        ),
    )
    monkeypatch.setattr("app.services.documents.paginate", AsyncMock(return_value=([], 0)))

    try:
        with TestClient(app) as client:
            other = _headers(other_trainer_id, "trainer")
            assert client.get(f"/api/v1/documents/{doc_id}", headers=other).status_code == 403
            assert client.get(f"/api/v1/documents/{doc_id}/chunks", headers=other).status_code == 403
            assert client.post(f"/api/v1/documents/{doc_id}/retry", headers=other).status_code == 403
            assert client.delete(f"/api/v1/documents/{doc_id}", headers=other).status_code == 403

            owner = _headers(owner_id, "trainer")
            assert client.get(f"/api/v1/documents/{doc_id}", headers=owner).status_code == 200
            assert client.get(f"/api/v1/documents/{doc_id}/chunks", headers=owner).status_code == 200
            assert client.post(f"/api/v1/documents/{doc_id}/retry", headers=owner).status_code == 202

            admin = _headers(uuid4(), "admin")
            assert client.get(f"/api/v1/documents/{doc_id}", headers=admin).status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_evaluation_detail_endpoint_success_404_and_authz(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _make_client()
    run_id = uuid4()
    course_id = uuid4()
    job_id = uuid4()
    case_id = uuid4()
    res_id = uuid4()
    now = datetime.now(UTC)

    run = SimpleNamespace(
        id=run_id,
        course_id=course_id,
        job_id=job_id,
        status="completed",
        config={"mode": "unit"},
        metrics={"error_count": 0},
        created_at=now,
    )
    result = SimpleNamespace(
        id=res_id,
        case_id=case_id,
        answer="The def keyword.",
        contexts=["def defines a function."],
        metrics={"grounded": True},
        error=None,
    )

    async def _fake_get_run(_session, q_id):
        return run if q_id == run_id else None

    monkeypatch.setattr("app.api.evaluation.repo.get_evaluation_run", _fake_get_run)
    monkeypatch.setattr("app.api.evaluation.repo.list_evaluation_results", AsyncMock(return_value=[result]))

    try:
        with TestClient(app) as client:
            # Unauthenticated -> 401
            assert client.get(f"/api/v1/evaluations/{run_id}").status_code == 401
            # Trainer & learner -> 403
            assert client.get(f"/api/v1/evaluations/{run_id}", headers=_headers(uuid4(), "trainer")).status_code == 403
            assert client.get(f"/api/v1/evaluations/{run_id}", headers=_headers(uuid4(), "learner")).status_code == 403
            # Admin on nonexistent run -> 404
            admin = _headers(uuid4(), "admin")
            assert client.get(f"/api/v1/evaluations/{uuid4()}", headers=admin).status_code == 404
            # Admin on existing run -> 200 with results
            ok = client.get(f"/api/v1/evaluations/{run_id}", headers=admin)
            assert ok.status_code == 200
            body = ok.json()
            assert body["id"] == str(run_id)
            assert body["status"] == "completed"
            assert body["metrics"] == {"error_count": 0}
            assert len(body["results"]) == 1
            assert body["results"][0]["answer"] == "The def keyword."
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "valid_url",
    [
        "postgresql+asyncpg://ai_test:pw@ai-postgres-test:5432/ai_learning_test",
        "postgresql+asyncpg://ai_test:pw@localhost:5432/ai_learning_live",
        "postgresql://ai_test:pw@127.0.0.1:5432/ai_learning_test",
    ],
)
def test_live_postgres_allowlist_accepts_explicit_local_targets(valid_url: str) -> None:
    assert validate_isolated_database_url(valid_url) == valid_url


@pytest.mark.parametrize(
    "invalid_url",
    [
        "",
        "sqlite+aiosqlite:///tmp/test.db",
        "postgresql+asyncpg://u:p@db.example.com:5432/ai_learning_test",
        "postgresql+asyncpg://u:p@localhost:5432/some_other_test",
        "postgresql+asyncpg://u:p@localhost:5432/ai_learning_quiz",
        "postgresql+asyncpg://u:p@ai-postgres-test:5432/postgres",
    ],
)
def test_live_postgres_allowlist_rejects_non_allowlisted_targets(invalid_url: str) -> None:
    with pytest.raises(SystemExit):
        validate_isolated_database_url(invalid_url)


@pytest.fixture(autouse=True)
def _stub_account_active(monkeypatch):
    """These tests exercise authz with token-only identities; skip the DB account lookup."""

    async def _active(db, user_id, role):  # noqa: ARG001
        return True

    monkeypatch.setattr("app.core.dependencies.account_is_active", _active)
