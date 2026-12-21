from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.ai.retrieval import ChunkRepository
from tests.ai.retrieval.fakes import FakeAsyncSession


@pytest.mark.asyncio
async def test_chunk_repository_keyword_and_semantic_search() -> None:
    org_id = uuid4()
    course_id = uuid4()
    chunk_id = uuid4()
    doc_id = uuid4()
    row = SimpleNamespace(
        chunk_id=chunk_id,
        document_id=doc_id,
        document_name="syllabus.pdf",
        page_number=3,
        content="Binary search runs in O(log n).",
        score=0.75,
    )
    session = FakeAsyncSession([row])
    repo = ChunkRepository(session)  # type: ignore[arg-type]

    kw_hits = await repo.keyword_search(
        org_id=org_id,
        course_id=course_id,
        query="binary search",
        limit=10,
    )
    assert len(kw_hits) == 1
    assert kw_hits[0].chunk_id == chunk_id
    assert kw_hits[0].document_name == "syllabus.pdf"
    assert "dc.course_id = :course_id" in session.executed[0][0]
    assert "d.status = 'ready'" in session.executed[0][0]
    assert "org_id" not in session.executed[0][0]
    assert session.executed[0][1] == {
        "course_id": course_id,
        "query": "binary search",
        "limit": 10,
    }

    sem_hits = await repo.semantic_search(
        org_id=org_id,
        course_id=course_id,
        query_embedding=[0.5, -0.25],
        limit=5,
    )
    assert len(sem_hits) == 1
    assert sem_hits[0].score == 0.75
    assert "dc.course_id = :course_id" in session.executed[1][0]
    assert "d.status = 'ready'" in session.executed[1][0]
    assert "org_id" not in session.executed[1][0]
    assert session.executed[1][1]["embedding"] == "[0.50000000,-0.25000000]"
    assert session.executed[1][1]["limit"] == 5
