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


def _seed_two_orgs(tmp_path):
    org_a, org_b = uuid4(), uuid4()
    course_a, course_b = uuid4(), uuid4()
    topic_a = uuid4()
    doc_a, doc_b, doc_other_course = str(uuid4()), str(uuid4()), str(uuid4())

    doc_repo = FakeDocumentRepository()
    chunk_repo = FakeChunkRepository()

    entries = [
        (doc_a, org_a, course_a, "python_a.txt", "Python def defines functions.", [1.0, 0.0, 0.0]),
        (doc_other_course, org_a, course_b, "python_b.txt", "Python def in another course.", [1.0, 0.0, 0.0]),
        (doc_b, org_b, course_a, "other_org.txt", "Python def in another org.", [1.0, 0.0, 0.0]),
    ]
    for doc_id, org_id, course_id, filename, text, emb in entries:
        doc_repo.add(
            DocumentForIngestion(
                document_id=doc_id,
                org_id=str(org_id),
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
    return org_a, org_b, course_a, course_b, topic_a, doc_a, doc_repo, chunk_repo


@pytest.mark.asyncio
async def test_retrieval_modes_isolation_and_adapter_mapping(tmp_path, monkeypatch):
    org_a, org_b, course_a, course_b, _, _, doc_repo, chunk_repo = _seed_two_orgs(tmp_path)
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
            org_id=org_a,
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
            org_id=org_a,
            course_id=course_a,
            query="quantum gravity",
            mode="keyword",
        )
        == []
    )

    # Cross-org & cross-course isolation via HybridTutorRetrieverAdapter
    tutor_adapter = HybridTutorRetrieverAdapter(retriever)
    ctx = await tutor_adapter("Python def", str(org_a), str(course_a))
    assert len(ctx) == 1
    assert ctx[0].document_name == "python_a.txt"
    assert ctx[0].page_number == 2
    assert ctx[0].chunk_id

    # Invalid UUID rejected explicitly
    with pytest.raises(ValueError, match="org_id"):
        await tutor_adapter("Python def", "not-a-uuid", str(course_a))

    # Judge adapter works with real chat() seam
    judge = LLMModuleJudgeAdapter(
        llm_client.chat,
        lambda role, content: ChatMessage(role=role, content=content),
    )
    verdict = await judge.structured_output(
        system_prompt="score",
        user_prompt="text",
        response_model=RerankScoresOutput,
        org_id=org_a,
    )
    assert verdict.scores[0].relevance == pytest.approx(0.9)


@pytest.mark.asyncio
async def test_retrieval_embedding_dimension_mismatch_raises(tmp_path, monkeypatch):
    org_a, _, course_a, _, _, _, doc_repo, chunk_repo = _seed_two_orgs(tmp_path)
    monkeypatch.setattr(llm_client, "_adapter_instance", _StubLLMAdapter([[1.0, 0.0]]))

    repo = InMemoryChunkRepository(doc_repo, chunk_repo)
    emb_adapter = LLMModuleEmbeddingAdapter(llm_client.embed)
    retriever = HybridRetriever(repo, emb_adapter)

    with pytest.raises(ValueError, match="dimension mismatch"):
        await retriever.retrieve(
            org_id=org_a,
            course_id=course_a,
            query="Python",
            mode="dense",
        )


@pytest.mark.asyncio
async def test_topic_retriever_adapter_enforces_ready_and_scope(tmp_path):
    org_a, org_b, course_a, course_b, topic_a, doc_a, doc_repo, chunk_repo = _seed_two_orgs(tmp_path)
    topic_repo = InMemoryTopicChunkRepository(doc_repo, chunk_repo, {doc_a: topic_a})
    adapter = TopicRetrieverAdapter(topic_repo)

    chunks = await adapter.get_topic_chunks(org_a, course_a, [topic_a])
    assert len(chunks) == 1
    assert chunks[0].document_name == "python_a.txt"
    assert await adapter.get_topic_chunks(org_b, course_a, [topic_a]) == []
    assert await adapter.get_topic_chunks(org_a, course_b, [topic_a]) == []

    doc_repo.statuses[doc_a] = DocumentStatus.FAILED
    assert await adapter.get_topic_chunks(org_a, course_a, [topic_a]) == []
