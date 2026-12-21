from collections.abc import Sequence
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from app.ai.contracts.common import validate_embedding_dimensions
from app.ai.ingestion.repository import (
    FakeChunkRepository,
    FakeDocumentRepository,
)
from app.ai.ingestion.types import DocumentStatus
from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.quality import cosine_similarity
from app.ai.retrieval.schemas import ChunkCandidate
from app.ai.retrieval.topic_adapter import TopicChunkRecord


def deterministic_chunk_id(document_id: str, chunk_index: int) -> UUID:
    """Deterministic chunk ID shared across in-memory retrieval consumers."""
    return uuid5(NAMESPACE_URL, f"{document_id}:{chunk_index}")


class InMemoryTopicRetriever:

    def __init__(
        self,
        doc_repo: FakeDocumentRepository,
        chunk_repo: FakeChunkRepository,
        document_topics: dict[str, UUID],
    ):
        self.doc_repo = doc_repo
        self.chunk_repo = chunk_repo
        self.document_topics = document_topics

    async def get_topic_chunks(
        self,
        org_id: UUID,
        course_id: UUID,
        topic_ids: list[UUID],
    ) -> list[SourceChunk]:

        results = []

        for document_id, document in self.doc_repo.documents.items():

            if document.org_id != str(org_id):
                continue

            if document.course_id != str(course_id):
                continue

            topic_id = self.document_topics.get(document_id)

            if topic_id not in topic_ids:
                continue

            if self.doc_repo.statuses.get(document_id) != DocumentStatus.READY:
                continue

            chunks = self.chunk_repo.chunks_by_document.get(
                document_id, []
            )

            for chunk in chunks:

                chunk_id = deterministic_chunk_id(document_id, chunk.chunk_index)

                results.append(
                    SourceChunk(
                        chunk_id=chunk_id,
                        topic_id=topic_id,
                        document_name=Path(document.file_path).name,
                        page_number=chunk.page_number,
                        content=chunk.text,
                    )
                )

        return results


class InMemoryTopicChunkRepository:
    """In-memory ``TopicChunkRepositoryProtocol`` backed by ingestion repos."""

    def __init__(
        self,
        doc_repo: FakeDocumentRepository,
        chunk_repo: FakeChunkRepository,
        document_topics: dict[str, UUID],
    ):
        self.doc_repo = doc_repo
        self.chunk_repo = chunk_repo
        self.document_topics = document_topics

    async def get_chunks_for_topics(
        self,
        *,
        org_id: UUID,
        course_id: UUID,
        topic_ids: Sequence[UUID],
    ) -> list[TopicChunkRecord]:
        topic_set = set(topic_ids)
        records: list[TopicChunkRecord] = []

        for document_id, document in self.doc_repo.documents.items():
            if document.org_id != str(org_id) or document.course_id != str(course_id):
                continue
            topic_id = self.document_topics.get(document_id)
            if topic_id not in topic_set:
                continue
            status = self.doc_repo.statuses.get(document_id)
            if status != DocumentStatus.READY:
                continue

            doc_uuid = UUID(document_id)
            doc_name = Path(document.file_path).name
            for chunk in self.chunk_repo.chunks_by_document.get(document_id, []):
                records.append(
                    TopicChunkRecord(
                        chunk_id=deterministic_chunk_id(document_id, chunk.chunk_index),
                        document_id=doc_uuid,
                        org_id=UUID(document.org_id),
                        course_id=UUID(document.course_id),
                        topic_id=topic_id,
                        document_name=doc_name,
                        page_number=chunk.page_number,
                        content=chunk.text,
                        document_status=status.value,
                    )
                )

        return records


class InMemoryChunkRepository:
    """In-memory ``ChunkRepositoryProtocol`` backed by ingestion repos.

    Enforces ``org_id``, ``course_id``, ``DocumentStatus.READY``, and strict
    embedding dimension matching.
    """

    def __init__(
        self,
        doc_repo: FakeDocumentRepository,
        chunk_repo: FakeChunkRepository,
    ):
        self.doc_repo = doc_repo
        self.chunk_repo = chunk_repo

    def _iter_ready_chunks(self, org_id: UUID, course_id: UUID):
        for document_id, document in self.doc_repo.documents.items():
            if document.org_id != str(org_id) or document.course_id != str(course_id):
                continue
            if self.doc_repo.statuses.get(document_id) != DocumentStatus.READY:
                continue
            doc_uuid = UUID(document_id)
            doc_name = Path(document.file_path).name
            for chunk in self.chunk_repo.chunks_by_document.get(document_id, []):
                if "prompt_injection_detected" in getattr(chunk, "guardrail_flags", ()):
                    continue
                yield doc_uuid, doc_name, deterministic_chunk_id(document_id, chunk.chunk_index), chunk

    async def keyword_search(
        self,
        *,
        org_id: UUID,
        course_id: UUID,
        query: str,
        limit: int = 20,
    ) -> list[ChunkCandidate]:
        terms = [t for t in query.casefold().split() if t]
        if not terms:
            return []

        hits: list[ChunkCandidate] = []
        for doc_uuid, doc_name, chunk_id, chunk in self._iter_ready_chunks(org_id, course_id):
            content_lower = chunk.text.casefold()
            matches = sum(1 for term in terms if term in content_lower)
            if matches == 0:
                continue
            score = matches / len(terms)
            hits.append(
                ChunkCandidate(
                    chunk_id=chunk_id,
                    document_id=doc_uuid,
                    document_name=doc_name,
                    page_number=chunk.page_number,
                    content=chunk.text,
                    score=score,
                )
            )

        hits.sort(key=lambda c: (-c.score, str(c.chunk_id)))
        return hits[:limit]

    async def semantic_search(
        self,
        *,
        org_id: UUID,
        course_id: UUID,
        query_embedding: Sequence[float],
        limit: int = 20,
    ) -> list[ChunkCandidate]:
        query_list = list(query_embedding)
        expected_dim = validate_embedding_dimensions([query_list])

        hits: list[ChunkCandidate] = []
        for doc_uuid, doc_name, chunk_id, chunk in self._iter_ready_chunks(org_id, course_id):
            validate_embedding_dimensions([chunk.embedding], expected_dim=expected_dim)
            score = cosine_similarity(query_list, chunk.embedding)
            hits.append(
                ChunkCandidate(
                    chunk_id=chunk_id,
                    document_id=doc_uuid,
                    document_name=doc_name,
                    page_number=chunk.page_number,
                    content=chunk.text,
                    score=score,
                )
            )

        hits.sort(key=lambda c: (-c.score, str(c.chunk_id)))
        return hits[:limit]
