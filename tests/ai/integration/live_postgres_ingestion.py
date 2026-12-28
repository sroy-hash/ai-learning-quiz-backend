"""Step 1: Live PostgreSQL ingestion + pgvector retrieval workflow.

Requires explicit opt-in via RUN_LIVE_POSTGRES_TESTS=1, an isolated DATABASE_URL
ending in _live or _test, and JWT_SECRET (>= 32 chars).
"""

from __future__ import annotations

import asyncio
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.ai.llm import embed
from app.ai.retrieval.repository import ChunkRepository
from app.main import app
from app.models.content import Document, DocumentChunk
from tests.ai.integration.live_postgres_common import (
    LIVE_MATERIAL_CONTENT,
    LIVE_MATERIAL_FILENAME,
    LiveFixtureState,
    bearer_headers,
    claim_and_run_job,
    create_synthetic_user,
    prepare_runtime,
    state_path_from_env,
)


async def main() -> None:
    engine, sf = prepare_runtime()
    state_path = state_path_from_env()
    state = LiveFixtureState.load(state_path)

    try:
        trainer_id = await create_synthetic_user(sf, "trainer", "Live Test Trainer")
        headers = bearer_headers(trainer_id, "trainer")

        with TestClient(app) as client:
            print("\n1. Creating isolated course and topic...")
            response = client.post(
                "/api/v1/courses",
                json={"title": f"Live Python Course {uuid4().hex[:6]}"},
                headers=headers,
            )
            assert response.status_code == 201, response.text
            course_id = UUID(response.json()["id"])

            response = client.post(
                f"/api/v1/courses/{course_id}/topics",
                json={"title": "Python Basics"},
                headers=headers,
            )
            assert response.status_code == 201, response.text
            topic_id = UUID(response.json()["id"])
            print(f"Course ID: {course_id} | Topic ID: {topic_id}")

            print("\n2. Uploading document...")
            response = client.post(
                f"/api/v1/courses/{course_id}/documents",
                files={
                    "file": (
                        LIVE_MATERIAL_FILENAME,
                        LIVE_MATERIAL_CONTENT.encode("utf-8"),
                    )
                },
                data={"topic_id": str(topic_id)},
                headers=headers,
            )
            assert response.status_code == 202, response.text
            document_id = UUID(response.json()["document"]["id"])
            print(f"Document ID: {document_id}")

            print("\n3. Processing real ingestion job...")
            await claim_and_run_job(sf, "ingest", "live-ingestion")

            print("\n4. Checking PostgreSQL persistence...")
            async with sf() as session:
                doc = await session.get(Document, document_id)
                assert doc is not None
                assert doc.status == "ready", doc.error_message

                chunks = (
                    await session.execute(
                        select(DocumentChunk)
                        .where(DocumentChunk.document_id == document_id)
                        .order_by(DocumentChunk.chunk_index.asc())
                    )
                ).scalars().all()

                assert len(chunks) > 0
                assert all(c.embedding is not None and len(c.embedding) == 1536 for c in chunks)
                assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
                print(f"Document status: {doc.status} | Stored chunks: {len(chunks)} | Dim: 1536")

            print("\n5. Testing real pgvector retrieval...")
            result = await embed(
                ["Which keyword defines a Python function?"],
                caller="live_pg_retrieval",
                course_id=str(course_id),
            )
            assert len(result.vectors[0]) == 1536

            async with sf() as session:
                repository = ChunkRepository(session)
                hits = await repository.semantic_search(
                    course_id=course_id,
                    query_embedding=result.vectors[0],
                    limit=5,
                )
                assert len(hits) > 0
                for hit in hits:
                    print(f"Source: {hit.document_name} | Score: {hit.score:.4f}")
                assert any("def" in hit.content.lower() for hit in hits)

            state.trainer_id = str(trainer_id)
            state.course_id = str(course_id)
            state.topic_id = str(topic_id)
            state.document_id = str(document_id)
            state.save(state_path)

            print("\nSUCCESS: Real ingestion and pgvector retrieval passed.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
