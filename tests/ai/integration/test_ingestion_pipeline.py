from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.ai.ingestion.pipeline import ingest_document
from app.ai.ingestion.repository import (
    DocumentForIngestion,
    FakeChunkRepository,
    FakeDocumentRepository,
)
from app.ai.ingestion.types import DocumentStatus
from tests.ai.integration.repositories import InMemoryChunkRepository


@pytest.mark.asyncio
async def test_ingestion_ready_and_idempotent_reingestion(tmp_path, monkeypatch):
    org_id = uuid4()
    course_id = uuid4()
    doc_id = str(uuid4())

    file_path = tmp_path / "notes.txt"
    file_path.write_text("Python functions use def. Python loops use for and while.")

    doc_repo = FakeDocumentRepository()
    chunk_repo = FakeChunkRepository()
    doc_repo.add(
        DocumentForIngestion(
            document_id=doc_id,
            org_id=str(org_id),
            course_id=str(course_id),
            file_path=str(file_path),
        )
    )

    async def fake_embed(texts, **kwargs):
        return SimpleNamespace(vectors=[[0.5, 0.5, 0.0] for _ in texts])

    monkeypatch.setattr("app.ai.ingestion.pipeline.embed", fake_embed)

    first = await ingest_document(
        doc_id,
        doc_repo=doc_repo,
        chunk_repo=chunk_repo,
        chunk_tokens=100,
        chunk_overlap=10,
    )
    assert first.status == DocumentStatus.READY
    assert first.chunk_count == 1
    assert doc_repo.statuses[doc_id] == DocumentStatus.READY
    assert len(chunk_repo.chunks_by_document[doc_id][0].embedding) == 3

    # Re-ingest same document: chunks must be replaced, not duplicated.
    second = await ingest_document(
        doc_id,
        doc_repo=doc_repo,
        chunk_repo=chunk_repo,
        chunk_tokens=100,
        chunk_overlap=10,
    )
    assert second.status == DocumentStatus.READY
    assert len(chunk_repo.chunks_by_document[doc_id]) == first.chunk_count


@pytest.mark.asyncio
async def test_failed_document_is_not_retrieved(tmp_path, monkeypatch):
    org_id = uuid4()
    course_id = uuid4()
    doc_id = str(uuid4())

    bad_file = tmp_path / "empty.txt"
    bad_file.write_text("   ")

    doc_repo = FakeDocumentRepository()
    chunk_repo = FakeChunkRepository()
    doc_repo.add(
        DocumentForIngestion(
            document_id=doc_id,
            org_id=str(org_id),
            course_id=str(course_id),
            file_path=str(bad_file),
        )
    )

    result = await ingest_document(
        doc_id,
        doc_repo=doc_repo,
        chunk_repo=chunk_repo,
        chunk_tokens=100,
        chunk_overlap=10,
    )
    assert result.status == DocumentStatus.FAILED
    assert doc_repo.statuses[doc_id] == DocumentStatus.FAILED

    retrieval_repo = InMemoryChunkRepository(doc_repo, chunk_repo)
    assert (
        await retrieval_repo.keyword_search(
            org_id=org_id, course_id=course_id, query="empty"
        )
        == []
    )


@pytest.mark.asyncio
async def test_ingestion_fails_on_embedding_count_mismatch(tmp_path, monkeypatch):
    org_id = uuid4()
    course_id = uuid4()
    doc_id = str(uuid4())

    file_path = tmp_path / "doc.txt"
    file_path.write_text("Some content for embedding count check.")

    doc_repo = FakeDocumentRepository()
    chunk_repo = FakeChunkRepository()
    doc_repo.add(
        DocumentForIngestion(
            document_id=doc_id,
            org_id=str(org_id),
            course_id=str(course_id),
            file_path=str(file_path),
        )
    )

    async def broken_embed(texts, **kwargs):
        return SimpleNamespace(vectors=[])

    monkeypatch.setattr("app.ai.ingestion.pipeline.embed", broken_embed)

    result = await ingest_document(
        doc_id,
        doc_repo=doc_repo,
        chunk_repo=chunk_repo,
        chunk_tokens=100,
        chunk_overlap=10,
    )
    assert result.status == DocumentStatus.FAILED
    assert "Embedding count mismatch" in (result.error_message or "")
