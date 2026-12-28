from uuid import uuid4

import pytest

from app.ai.ingestion.repository import (
    DocumentForIngestion,
    FakeChunkRepository,
    FakeDocumentRepository,
)
from app.ai.ingestion.types import DocumentStatus, EmbeddedChunk
from app.ai.llm import ChatMessage, ChatResult, EmbeddingResult
from app.ai.llm.base import LLMAdapter
from app.ai.llm import client as llm_client
from app.ai.retrieval import (
    HybridRetriever,
    HybridTutorRetrieverAdapter,
    LLMModuleEmbeddingAdapter,
    LLMModuleJudgeAdapter,
    RerankScoresOutput,
    RetrievalSettings,
    TopicRetrieverAdapter,
)
from tests.ai.integration.repositories import (
    InMemoryChunkRepository,
    InMemoryTopicChunkRepository,
)


class _StubLLMAdapter(LLMAdapter):
    name = "stub"

    def __init__(self, vectors: list[list[float]]):
        self._vectors = vectors

    async def chat(self, messages, *, model, response_model=None, temperature=0.0):
        parsed = None
        if response_model is RerankScoresOutput:
            parsed = RerankScoresOutput(scores=[{"index": 0, "relevance": 0.9}])
        return ChatResult(
            text="ok",
            parsed=parsed,
            model=model,
            duration_ms=1,
        )

    async def embed(self, texts, *, model):
        return EmbeddingResult(vectors=self._vectors, model=model, duration_ms=1)


def _seed_courses(tmp_path):
    course_a, course_b = uuid4(), uuid4()
    topic_a = uuid4()
    doc_a, doc_other_course = str(uuid4()), str(uuid4())

    doc_repo = FakeDocumentRepository()
    chunk_repo = FakeChunkRepository()

    entries = [
        (doc_a, course_a, "python_a.txt", "Python def defines functions.", [1.0, 0.0, 0.0]),
        (doc_other_course, course_b, "python_b.txt", "Python def in another course.", [1.0, 0.0, 0.0]),
    ]
    for doc_id, course_id, filename, text, emb in entries:
        doc_repo.add(
            DocumentForIngestion(
                document_id=doc_id,
                course_id=str(course_id),
                file_path=str(tmp_path / filename),
            )
        )
        doc_repo.statuses[doc_id] = DocumentStatus.READY
        chunk_repo.chunks_by_document[doc_id] = [
            EmbeddedChunk(
                document_id=doc_id,
                page_number=2,
                text=text,
                token_count=6,
                chunk_index=0,
                embedding=emb,
            )
        ]
    return course_a, course_b, topic_a, doc_a, doc_repo, chunk_repo


@pytest.mark.asyncio
async def test_retrieval_modes_isolation_and_adapter_mapping(tmp_path, monkeypatch):
    course_a, course_b, _, _, doc_repo, chunk_repo = _seed_courses(tmp_path)
    monkeypatch.setattr(llm_client, "_adapter_instance", _StubLLMAdapter([[1.0, 0.0, 0.0]]))

    repo = InMemoryChunkRepository(doc_repo, chunk_repo)
    emb_adapter = LLMModuleEmbeddingAdapter(llm_client.embed, caller="retrieval_test")
    retriever = HybridRetriever(
        repo,
        emb_adapter,
        settings=RetrievalSettings(min_rrf_score=0.0, min_dense_score=0.25, min_keyword_score=0.01),
    )

    for mode in ("keyword", "dense", "hybrid"):
        hits = await retriever.retrieve(
            course_id=course_a,
            query="Python def functions",
            mode=mode,
        )
        assert len(hits) == 1
        assert hits[0].document == "python_a.txt"
        assert "another" not in hits[0].content

    # Empty search results for unmatched query in keyword mode
    assert (
        await retriever.retrieve(
            course_id=course_a,
            query="quantum gravity",
            mode="keyword",
        )
        == []
    )

    # Cross-course isolation via HybridTutorRetrieverAdapter
    tutor_adapter = HybridTutorRetrieverAdapter(retriever)
    ctx = await tutor_adapter("Python def", str(course_a))
    assert len(ctx) == 1
    assert ctx[0].document_name == "python_a.txt"
    assert ctx[0].page_number == 2
    assert ctx[0].chunk_id

    # Invalid UUID rejected explicitly
    with pytest.raises(ValueError, match="course_id"):
        await tutor_adapter("Python def", "not-a-uuid")

    # Judge adapter works with real chat() seam
    judge = LLMModuleJudgeAdapter(
        llm_client.chat,
        lambda role, content: ChatMessage(role=role, content=content),
    )
    verdict = await judge.structured_output(
        system_prompt="score",
        user_prompt="text",
        response_model=RerankScoresOutput,
        course_id=course_a,
    )
    assert verdict.scores[0].relevance == pytest.approx(0.9)


@pytest.mark.asyncio
async def test_retrieval_embedding_dimension_mismatch_raises(tmp_path, monkeypatch):
    course_a, _, _, _, doc_repo, chunk_repo = _seed_courses(tmp_path)
    monkeypatch.setattr(llm_client, "_adapter_instance", _StubLLMAdapter([[1.0, 0.0]]))

    repo = InMemoryChunkRepository(doc_repo, chunk_repo)
    emb_adapter = LLMModuleEmbeddingAdapter(llm_client.embed)
    retriever = HybridRetriever(repo, emb_adapter)

    with pytest.raises(ValueError, match="dimension mismatch"):
        await retriever.retrieve(
            course_id=course_a,
            query="Python",
            mode="dense",
        )


@pytest.mark.asyncio
async def test_topic_retriever_adapter_enforces_ready_and_scope(tmp_path):
    course_a, course_b, topic_a, doc_a, doc_repo, chunk_repo = _seed_courses(tmp_path)
    topic_repo = InMemoryTopicChunkRepository(doc_repo, chunk_repo, {doc_a: topic_a})
    adapter = TopicRetrieverAdapter(topic_repo)

    chunks = await adapter.get_topic_chunks(course_a, [topic_a])
    assert len(chunks) == 1
    assert chunks[0].document_name == "python_a.txt"
    assert await adapter.get_topic_chunks(course_b, [topic_a]) == []

    doc_repo.statuses[doc_a] = DocumentStatus.FAILED
    assert await adapter.get_topic_chunks(course_a, [topic_a]) == []
