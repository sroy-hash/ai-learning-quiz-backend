"""Isolated API and storage tests adapted from backend-sudeep to single-org v2."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.core import rate_limit
from app.core.config import settings
from app.core.database import get_session
from app.core.security import create_access_token
from app.main import app
from app.models.content import Document
from app.models.platform import AiJob
from app.services import storage


def _make_isolated_session(*, fail_on_commit: bool = False):
    added: list[object] = []
    session = MagicMock()

    def _add(obj: object) -> None:
        added.append(obj)

    async def _flush() -> None:
        now = datetime.now(UTC)
        for obj in added:
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()
            if isinstance(obj, Document):
                if getattr(obj, "status", None) is None:
                    obj.status = "uploaded"
                if getattr(obj, "created_at", None) is None:
                    obj.created_at = now
                if getattr(obj, "chunk_count", None) is None:
                    obj.chunk_count = 0
            if isinstance(obj, AiJob) and getattr(obj, "created_at", None) is None:
                obj.created_at = now

    async def _refresh(_obj: object) -> None:
        return None

    async def _commit() -> None:
        if fail_on_commit:
            raise RuntimeError("simulated DB failure")

    session.add = _add
    session.flush = AsyncMock(side_effect=_flush)
    session.scalar = AsyncMock(return_value=0)
    session.refresh = AsyncMock(side_effect=_refresh)
    session.commit = AsyncMock(side_effect=_commit)
    return session, added


@pytest.fixture
def isolated_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    rate_limit._requests.clear()
    session, added = _make_isolated_session()

    async def _override_session():
        yield session

    app.dependency_overrides[get_session] = _override_session
    try:
        with TestClient(app) as client:
            yield client, session, added, tmp_path
    finally:
        app.dependency_overrides.clear()


def test_swagger_and_openapi_expose_multipart_document_upload(isolated_client) -> None:
    client, _, _, _ = isolated_client

    docs_resp = client.get("/docs")
    assert docs_resp.status_code == 200

    schema = client.get("/openapi.json").json()
    path_item = schema["paths"]["/api/v1/courses/{course_id}/documents"]["post"]
    assert "multipart/form-data" in path_item["requestBody"]["content"]
    assert "security" in path_item
    assert "202" in path_item["responses"]


def test_upload_markdown_success_creates_document_and_ingest_job(
    isolated_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _, added, tmp_path = isolated_client
    course_id = uuid4()
    trainer_id = uuid4()
    token = create_access_token(trainer_id, "trainer")

    monkeypatch.setattr(
        "app.services.courses.repo.get_course",
        AsyncMock(return_value=SimpleNamespace(id=course_id, created_by=trainer_id)),
    )
    monkeypatch.setattr(
        "app.services.documents.repo.get_by_content_hash",
        AsyncMock(return_value=None),
    )

    resp = client.post(
        f"/api/v1/courses/{course_id}/documents",
        headers={"Authorization": f"Bearer {token}"},
        files={
            "file": (
                "sample_notes.md",
                b"# Neural Networks\n\nBackpropagation computes gradients.\n",
                "text/markdown",
            )
        },
    )
    assert resp.status_code == 202, resp.text
    body = resp.json()
    assert body["document"]["filename"] == "sample_notes.md"
    assert body["document"]["mime_type"] == "text/markdown"
    assert body["document"]["status"] == "uploaded"
    assert UUID(body["job_id"])

    docs = [o for o in added if isinstance(o, Document)]
    jobs = [o for o in added if isinstance(o, AiJob)]
    assert len(docs) == 1
    assert len(jobs) == 1
    assert jobs[0].type == "ingest"
    assert jobs[0].payload == {"document_id": str(docs[0].id), "course_id": str(course_id)}
    assert jobs[0].course_id == course_id
    assert Path(docs[0].storage_path).exists()
    assert Path(docs[0].storage_path).is_relative_to(tmp_path)


def test_upload_auth_and_validation_errors(isolated_client, monkeypatch: pytest.MonkeyPatch) -> None:
    client, _, _, _ = isolated_client
    course_id = uuid4()
    trainer_id = uuid4()
    learner_id = uuid4()

    unauth = client.post(
        f"/api/v1/courses/{course_id}/documents",
        files={"file": ("notes.md", b"# hi", "text/markdown")},
    )
    assert unauth.status_code == 401

    learner_token = create_access_token(learner_id, "learner")
    forbidden = client.post(
        f"/api/v1/courses/{course_id}/documents",
        headers={"Authorization": f"Bearer {learner_token}"},
        files={"file": ("notes.md", b"# hi", "text/markdown")},
    )
    assert forbidden.status_code == 403

    trainer_token = create_access_token(trainer_id, "trainer")

    monkeypatch.setattr("app.services.courses.repo.get_course", AsyncMock(return_value=None))
    missing_course = client.post(
        f"/api/v1/courses/{course_id}/documents",
        headers={"Authorization": f"Bearer {trainer_token}"},
        files={"file": ("notes.md", b"# hi", "text/markdown")},
    )
    assert missing_course.status_code == 404

    monkeypatch.setattr(
        "app.services.courses.repo.get_course",
        AsyncMock(return_value=SimpleNamespace(id=course_id, created_by=trainer_id)),
    )
    bad_type = client.post(
        f"/api/v1/courses/{course_id}/documents",
        headers={"Authorization": f"Bearer {trainer_token}"},
        files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
    )
    assert bad_type.status_code == 415

    monkeypatch.setattr(settings, "max_upload_bytes", 10)
    too_large = client.post(
        f"/api/v1/courses/{course_id}/documents",
        headers={"Authorization": f"Bearer {trainer_token}"},
        files={"file": ("big.md", b"x" * 20, "text/markdown")},
    )
    assert too_large.status_code == 413


def test_upload_db_failure_cleans_up_orphaned_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    rate_limit._requests.clear()
    session, _ = _make_isolated_session(fail_on_commit=True)

    async def _override_session():
        yield session

    app.dependency_overrides[get_session] = _override_session
    course_id = uuid4()
    trainer_id = uuid4()
    trainer_token = create_access_token(trainer_id, "trainer")
    monkeypatch.setattr(
        "app.services.courses.repo.get_course",
        AsyncMock(return_value=SimpleNamespace(id=course_id, created_by=trainer_id)),
    )
    monkeypatch.setattr(
        "app.services.documents.repo.get_by_content_hash",
        AsyncMock(return_value=None),
    )

    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                f"/api/v1/courses/{course_id}/documents",
                headers={"Authorization": f"Bearer {trainer_token}"},
                files={"file": ("sample_notes.md", b"# Test\n\nContent.\n", "text/markdown")},
            )
            assert resp.status_code == 500
            assert resp.json()["error"]["code"] == "internal_error"
    finally:
        app.dependency_overrides.clear()

    assert list(tmp_path.rglob("*.md")) == []


def test_storage_upload_root_falls_back_only_in_local_dev(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(settings, "environment", "dev")
    monkeypatch.setattr(settings, "upload_dir", "/data/uploads")

    orig_mkdir = Path.mkdir

    def _patched_mkdir(
        self: Path, mode: int = 0o777, parents: bool = False, exist_ok: bool = False
    ) -> None:
        if str(self) == "/data/uploads":
            raise OSError(30, "Read-only file system")
        orig_mkdir(self, mode=mode, parents=parents, exist_ok=exist_ok)

    monkeypatch.setattr(Path, "mkdir", _patched_mkdir)
    resolved = storage.upload_root()
    assert resolved.is_absolute()
    assert resolved == (tmp_path / "uploads").resolve()
    assert resolved.exists()


def test_storage_upload_root_fails_clearly_in_production(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "upload_dir", "/data/uploads")

    orig_mkdir = Path.mkdir

    def _patched_mkdir(
        self: Path, mode: int = 0o777, parents: bool = False, exist_ok: bool = False
    ) -> None:
        if str(self) == "/data/uploads":
            raise OSError(30, "Read-only file system")
        orig_mkdir(self, mode=mode, parents=parents, exist_ok=exist_ok)

    monkeypatch.setattr(Path, "mkdir", _patched_mkdir)
    with pytest.raises(RuntimeError, match="not writable"):
        storage.upload_root()
    assert not (tmp_path / "uploads").exists()


def test_storage_upload_root_verifies_actual_writability_not_just_mkdir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    readonly_dir = tmp_path / "readonly_uploads"
    readonly_dir.mkdir()
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "upload_dir", str(readonly_dir))

    def _deny_write(*_args, **_kwargs):
        raise PermissionError("Simulated read-only mount")

    monkeypatch.setattr(storage.tempfile, "NamedTemporaryFile", _deny_write)
    with pytest.raises(RuntimeError, match="not writable"):
        storage.upload_root()


@pytest.fixture(autouse=True)
def _stub_account_active(monkeypatch):
    """These tests exercise authz with token-only identities; skip the DB account lookup."""

    async def _active(db, user_id, role):  # noqa: ARG001
        return True

    monkeypatch.setattr("app.core.dependencies.account_is_active", _active)
