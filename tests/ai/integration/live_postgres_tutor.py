"""Step 5: Live PostgreSQL AI Tutor SSE, grounding, citations, and refusal workflow."""

from __future__ import annotations

import asyncio
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.content import DocumentChunk
from app.models.tutor import TutorMessage, TutorMessageCitation
from tests.ai.integration.live_postgres_common import (
    LiveFixtureState,
    bearer_headers,
    ensure_course_and_document,
    ensure_enrolled_learner,
    prepare_runtime,
    state_path_from_env,
)


async def main() -> None:
    engine, sf = prepare_runtime()
    state_path = state_path_from_env()
    state = LiveFixtureState.load(state_path)

    try:
        with TestClient(app) as client:
            trainer_id, course_id, _, _ = await ensure_course_and_document(sf, client, state)
            learner_id = await ensure_enrolled_learner(sf, client, state, course_id, trainer_id)
            headers = bearer_headers(learner_id, "learner")

            print("\n1. Creating tutor conversation...")
            response = client.post(
                f"/api/v1/courses/{course_id}/tutor/conversations",
                json={"title": "Live Python Study Session"},
                headers=headers,
            )
            assert response.status_code == 201, response.text
            conversation_id = UUID(response.json()["id"])
            url = f"/api/v1/tutor/conversations/{conversation_id}/messages"

            questions = [
                ("Which keyword defines a Python function?", "def"),
                ("And how do I send a value back from that function?", "return"),
                ("What is the current population of Mars?", None),
            ]

            for i, (question, expected_keyword) in enumerate(questions):
                print(f"\n{i + 2}. Question: {question}")
                response = client.post(url, json={"content": question}, headers=headers)
                assert response.status_code == 200, response.text
                assert "event: token" in response.text
                assert "event: citations" in response.text
                assert "event: done" in response.text

                async with sf() as session:
                    messages = (
                        await session.execute(
                            select(TutorMessage)
                            .where(
                                TutorMessage.conversation_id == conversation_id,
                                TutorMessage.role == "assistant",
                            )
                            .order_by(TutorMessage.created_at.asc())
                        )
                    ).scalars().all()
                    assert len(messages) == i + 1
                    answer = messages[-1]

                    citations = (
                        await session.execute(
                            select(TutorMessageCitation).where(
                                TutorMessageCitation.message_id == answer.id
                            )
                        )
                    ).scalars().all()

                    if expected_keyword is not None:
                        assert answer.grounded is True
                        assert len(citations) > 0
                        assert expected_keyword in answer.content.lower()
                        for citation in citations:
                            chunk = await session.get(DocumentChunk, citation.chunk_id)
                            assert chunk is not None and chunk.course_id == course_id
                    else:
                        assert len(citations) == 0
                        assert answer.content.strip() == (
                            "I could not find this in the course material."
                        )

            state.save(state_path)
            print("\nSUCCESS: Real AI Tutor lifecycle passed.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
