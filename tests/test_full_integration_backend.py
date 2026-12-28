"""Deterministic tests for the unified single-org v2 backend integration.

Covers OpenAPI route surface, single-org JWT + 4-role RBAC, usage event caller
mapping, unified job handler registry, and MCP backend adapter construction.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token, decode_access_token
from app.main import app
from app.repositories.usage import map_caller_to_kind
from app.services.job_handlers import build_default_handlers, dispatch_job

ALLOWED_DB_USAGE_KINDS = {
    "embedding",
    "rerank",
    "quiz_generation",
    "assignment_generation",
    "grading",
    "tutor",
    "evaluation",
}


def test_openapi_exposes_all_integrated_v1_routes() -> None:
    client = TestClient(app)
    paths = client.get("/openapi.json").json()["paths"]
    expected_prefixes = (
        "/api/v1/health",
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
        "/api/v1/auth/logout",
        "/api/v1/auth/me",
        "/api/v1/auth/accept-invite",
        "/api/v1/courses",
        "/api/v1/courses/{course_id}/documents",
        "/api/v1/courses/{course_id}/search",
        "/api/v1/courses/{course_id}/quizzes",
        "/api/v1/courses/{course_id}/quizzes/generate",
        "/api/v1/courses/{course_id}/assignments",
        "/api/v1/courses/{course_id}/assignments/generate",
        "/api/v1/assignments/{assignment_id}/submissions",
        "/api/v1/courses/{course_id}/tutor/conversations",
        "/api/v1/tutor/conversations/{conversation_id}",
        "/api/v1/tutor/conversations/{conversation_id}/messages",
        "/api/v1/jobs/{job_id}",
        "/api/v1/courses/{course_id}/eval-cases",
        "/api/v1/courses/{course_id}/evaluations",
        "/api/v1/evaluations",
        "/api/v1/analytics/quizzes/{quiz_id}",
        "/api/v1/analytics/courses/{course_id}/weak-topics",
        "/api/v1/me/progress",
        "/api/v1/analytics/usage",
    )
    missing = [p for p in expected_prefixes if p not in paths]
    assert missing == [], f"Missing routes: {missing}"
    assert not any(p.startswith("/api/v1/orgs") for p in paths), "Obsolete /orgs routes must not be mounted"


def test_single_org_jwt_has_no_org_id_and_preserves_role() -> None:
    uid = uuid.uuid4()
    for role in ("super_admin", "admin", "trainer", "learner"):
        token = create_access_token(uid, role)
        payload = decode_access_token(token)
        assert payload["sub"] == str(uid)
        assert payload["role"] == role
        assert "org_id" not in payload


@pytest.mark.parametrize(
    ("caller", "call_type", "expected"),
    [
        ("ingestion", "embedding", "embedding"),
        ("retrieval", "embedding", "embedding"),
        ("retrieval_reranker", "chat", "rerank"),
        ("quiz_generation", "chat", "quiz_generation"),
        ("quiz_judge", "chat", "quiz_generation"),
        ("assignment_generation", "chat", "assignment_generation"),
        ("assignment_evaluation", "chat", "grading"),
        ("tutor", "chat", "tutor"),
        ("tutor_grounding", "chat", "tutor"),
        ("tutor_stream", "chat", "tutor"),
        ("evaluation", "chat", "evaluation"),
        ("unknown_caller", "chat", "tutor"),
        ("unknown_caller", "embedding", "embedding"),
    ],
)
def test_usage_caller_maps_to_valid_db_kind(caller: str, call_type: str, expected: str) -> None:
    mapped = map_caller_to_kind(caller, call_type)
    assert mapped == expected
    assert mapped in ALLOWED_DB_USAGE_KINDS


def test_unified_job_handlers_cover_all_schema_job_types() -> None:
    handlers = build_default_handlers()
    expected = {"ingest", "quiz_generation", "assignment_generation", "grading", "evaluation"}
    assert expected == set(handlers.keys())
    assert all(callable(fn) for fn in handlers.values())


@pytest.mark.asyncio
async def test_dispatch_job_rejects_unknown_job_type() -> None:
    with pytest.raises(ValueError, match="Unknown job type"):
        await dispatch_job(job_type="nonexistent_job", payload={})


def test_protected_endpoints_reject_missing_token_and_wrong_role() -> None:
    client = TestClient(app)
    course_id = uuid.uuid4()
    job_id = uuid.uuid4()
    assert client.get(f"/api/v1/jobs/{job_id}").status_code == 401
    assert client.get(f"/api/v1/courses/{course_id}/tutor/conversations").status_code == 401
    assert client.get("/api/v1/analytics/usage").status_code == 401
    assert client.get(f"/api/v1/courses/{course_id}/eval-cases").status_code == 401

    learner_headers = {"Authorization": f"Bearer {create_access_token(uuid.uuid4(), 'learner')}"}
    assert client.get("/api/v1/analytics/usage", headers=learner_headers).status_code == 403
    assert client.get(f"/api/v1/courses/{course_id}/eval-cases", headers=learner_headers).status_code == 403
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/assignments/generate",
            json={"topic_ids": [str(uuid.uuid4())]},
            headers=learner_headers,
        ).status_code
        == 403
    )


def test_mcp_backend_adapters_importable() -> None:
    from app.ai.mcp_server import backend_adapters

    assert hasattr(backend_adapters, "SQLPublishedQuizRepository")
    assert hasattr(backend_adapters, "SQLCourseTopicsRepository")
    assert hasattr(backend_adapters, "SQLTopicChunkRepository")


@pytest.fixture(autouse=True)
def _stub_account_active(monkeypatch):
    """These tests exercise authz with token-only identities; skip the DB account lookup."""

    async def _active(db, user_id, role):  # noqa: ARG001
        return True

    monkeypatch.setattr("app.core.dependencies.account_is_active", _active)
