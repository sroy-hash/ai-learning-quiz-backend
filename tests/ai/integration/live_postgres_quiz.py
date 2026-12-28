"""Step 2: Live PostgreSQL quiz generation workflow.

Uses state from step 1 when LIVE_PG_STATE_FILE is set; otherwise bootstraps
its own isolated course and ingested document.
"""

from __future__ import annotations

import asyncio
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.content import DocumentChunk
from app.models.quizzes import Question, QuestionSource, Quiz
from tests.ai.integration.live_postgres_common import (
    LiveFixtureState,
    bearer_headers,
    claim_and_run_job,
    ensure_course_and_document,
    prepare_runtime,
    state_path_from_env,
)


async def main() -> None:
    engine, sf = prepare_runtime()
    state_path = state_path_from_env()
    state = LiveFixtureState.load(state_path)

    try:
        with TestClient(app) as client:
            trainer_id, course_id, topic_id, _ = await ensure_course_and_document(sf, client, state)
            headers = bearer_headers(trainer_id, "trainer")

            print("\n1. Requesting quiz generation...")
            response = client.post(
                f"/api/v1/courses/{course_id}/quizzes/generate",
                json={
                    "topic_ids": [str(topic_id)],
                    "question_counts": {"mcq": 1, "fill_blank": 0},
                    "difficulty": "easy",
                },
                headers=headers,
            )
            assert response.status_code == 202, response.text

            print("\n2. Processing quiz generation job...")
            completed = await claim_and_run_job(sf, "quiz_generation", "live-quiz")
            assert str(completed.payload["course_id"]) == str(course_id)
            quiz_id = UUID(completed.result["quiz_id"])

            print("\n3. Verifying quiz persistence and source attribution...")
            async with sf() as session:
                quiz = await session.get(Quiz, quiz_id)
                assert quiz is not None
                assert quiz.status == "draft"
                assert quiz.course_id == course_id

                questions = (
                    await session.execute(select(Question).where(Question.quiz_id == quiz_id))
                ).scalars().all()
                assert len(questions) == 1

                for question in questions:
                    assert question.type == "mcq"
                    assert isinstance(question.options, list) and len(question.options) == 4
                    assert len({o.strip().lower() for o in question.options}) == 4
                    assert question.correct_index is not None and 0 <= question.correct_index <= 3
                    assert question.explanation and len(question.explanation.strip()) > 0
                    assert question.embedding is not None and len(question.embedding) == 1536

                    sources = (
                        await session.execute(
                            select(QuestionSource).where(QuestionSource.question_id == question.id)
                        )
                    ).scalars().all()
                    assert len(sources) > 0
                    for source in sources:
                        chunk = await session.get(DocumentChunk, source.chunk_id)
                        assert chunk is not None and chunk.course_id == course_id

                    print(f"Question: {question.text}")
                    print(f"Correct answer: {question.options[question.correct_index]}")

            state.quiz_id = str(quiz_id)
            state.save(state_path)
            print("\nSUCCESS: Real quiz generation passed.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
