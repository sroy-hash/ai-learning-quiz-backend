from uuid import uuid4
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.ai.ingestion.pipeline import ingest_document
from app.ai.ingestion.repository import (
    DocumentForIngestion,
    FakeDocumentRepository,
    FakeChunkRepository,
)
from app.ai.ingestion.types import DocumentStatus
from app.ai.quiz.pipeline import generate_quiz

from tests.ai.quiz.fakes import (
    FakeLLMClient,
    FakeQuizRepository,
)
from tests.ai.integration.repositories import (
    InMemoryTopicRetriever,
)


@pytest.mark.asyncio
async def test_document_to_quiz(tmp_path, monkeypatch):

    org_id = uuid4()
    course_id = uuid4()
    topic_id = uuid4()
    document_id = str(uuid4())
    tutor_id = uuid4()

    # 1. Create learning material
    file_path = tmp_path / "python_basics.txt"

    file_path.write_text(
        "Python uses the def keyword to define functions. "
        "Functions allow developers to reuse code."
    )

    # 2. Create temporary repositories
    doc_repo = FakeDocumentRepository()
    chunk_repo = FakeChunkRepository()

    doc_repo.add(
        DocumentForIngestion(
            document_id=document_id,
            org_id=str(org_id),
            course_id=str(course_id),
            file_path=str(file_path),
        )
    )

    # 3. Mock the embedding model
    async def fake_embed(texts, **kwargs):
        return SimpleNamespace(
            vectors=[[1.0, 0.0, 0.0] for _ in texts]
        )

    monkeypatch.setattr(
        "app.ai.ingestion.pipeline.embed",
        fake_embed,
    )

    # 4. Run actual ingestion
    result = await ingest_document(
        document_id,
        doc_repo=doc_repo,
        chunk_repo=chunk_repo,
        chunk_tokens=100,
        chunk_overlap=10,
    )

    assert result.status == DocumentStatus.READY, result.error_message
    assert result.chunk_count > 0

    # 5. Retrieve ingested content
    retriever = InMemoryTopicRetriever(
        doc_repo,
        chunk_repo,
        {document_id: topic_id},
    )

    chunks = await retriever.get_topic_chunks(
        org_id,
        course_id,
        [topic_id],
    )

    assert len(chunks) > 0
    assert "def keyword" in chunks[0].content

    # 6. Prepare a mocked generated question
    llm = FakeLLMClient({
        "questions": [{
            "type": "mcq",
            "text": "Which keyword defines a Python function?",
            "options": ["def", "for", "try", "del"],
            "correct_index": 0,
            "explanation": "Python uses def to define functions.",
            "topic_id": str(topic_id),
            "source_chunk_ids": [
                str(chunks[0].chunk_id)
            ],
        }]
    })

    quiz_repo = FakeQuizRepository()

    # 7. Run actual quiz pipeline
    quiz_id = await generate_quiz(
        org_id=org_id,
        course_id=course_id,
        created_by=tutor_id,
        topic_ids=[topic_id],
        mcq_count=1,
        fill_blank_count=0,
        difficulty="easy",
        retriever=retriever,
        llm=llm,
        repository=quiz_repo,
    )

    # 8. Verify saved quiz
    assert quiz_id in quiz_repo.quizzes

    record = quiz_repo.quizzes[quiz_id]

    assert record["status"] == "draft"
    assert record["org_id"] == org_id
    assert record["course_id"] == course_id
    assert len(record["quiz"].questions) == 1

    question = record["quiz"].questions[0]

    assert question.options[question.correct_index] == "def"
    assert question.source_chunk_ids == [chunks[0].chunk_id]


@pytest.mark.asyncio
async def test_topic_retrieval_isolation(tmp_path):

    from app.ai.ingestion.types import EmbeddedChunk

    org_id = uuid4()
    course_id = uuid4()
    topic_id = uuid4()
    document_id = str(uuid4())

    doc_repo = FakeDocumentRepository()
    chunk_repo = FakeChunkRepository()

    doc_repo.add(
        DocumentForIngestion(
            document_id=document_id,
            org_id=str(org_id),
            course_id=str(course_id),
            file_path=str(tmp_path / "python.txt"),
        )
    )

    await doc_repo.set_document_status(
        document_id,
        DocumentStatus.READY,
    )

    await chunk_repo.insert_chunks([
        EmbeddedChunk(
            document_id=document_id,
            page_number=1,
            text="Python is a programming language.",
            token_count=6,
            chunk_index=0,
            embedding=[1.0, 0.0, 0.0],
        )
    ])

    retriever = InMemoryTopicRetriever(
        doc_repo,
        chunk_repo,
        {document_id: topic_id},
    )

    # Correct organisation, course and topic
    chunks = await retriever.get_topic_chunks(
        org_id, course_id, [topic_id]
    )
    assert len(chunks) == 1

    # Wrong organisation
    assert await retriever.get_topic_chunks(
        uuid4(), course_id, [topic_id]
    ) == []

    # Wrong course
    assert await retriever.get_topic_chunks(
        org_id, uuid4(), [topic_id]
    ) == []

    # Wrong topic
    assert await retriever.get_topic_chunks(
        org_id, course_id, [uuid4()]
    ) == []

    # Document still processing
    await doc_repo.set_document_status(
        document_id,
        DocumentStatus.PROCESSING,
    )

    assert await retriever.get_topic_chunks(
        org_id, course_id, [topic_id]
    ) == []

    # Failed document
    await doc_repo.set_document_status(
        document_id,
        DocumentStatus.FAILED,
    )

    assert await retriever.get_topic_chunks(
        org_id, course_id, [topic_id]
    ) == []
