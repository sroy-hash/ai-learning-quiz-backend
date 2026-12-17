from pathlib import Path
from uuid import UUID, uuid5, NAMESPACE_URL

from app.ai.ingestion.repository import (
    FakeDocumentRepository,
    FakeChunkRepository,
)
from app.ai.ingestion.types import DocumentStatus
from app.ai.quiz.dependencies import SourceChunk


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

                chunk_id = uuid5(
                    NAMESPACE_URL,
                    f"{document_id}:{chunk.chunk_index}"
                )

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
