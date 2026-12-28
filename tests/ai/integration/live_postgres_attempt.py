"""Step 3: Live PostgreSQL learner quiz attempt and answer-key protection workflow.

Uses state from step 2 when LIVE_PG_STATE_FILE is set; otherwise bootstraps
its own isolated course, document, and quiz.
"""

from __future__ import annotations

import asyncio
from uuid import UUID

from fastapi.testclient import TestClient

from app.main import app
from app.models.quizzes import Quiz
from tests.ai.integration.live_postgres_common import (
    LiveFixtureState,
    bearer_headers,
    claim_and_run_job,
    create_synthetic_user,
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
            trainer = bearer_headers(trainer_id, "trainer")

            if state.quiz_id:
                quiz_id = UUID(state.quiz_id)
                async with sf() as session:
                    quiz = await session.get(Quiz, quiz_id)
                    assert quiz is not None
            else:
                resp = client.post(
                    f"/api/v1/courses/{course_id}/quizzes/generate",
                    json={
                        "topic_ids": [str(topic_id)],
                        "question_counts": {"mcq": 1, "fill_blank": 0},
                        "difficulty": "easy",
                    },
                    headers=trainer,
                )
                assert resp.status_code == 202, resp.text
                completed = await claim_and_run_job(sf, "quiz_generation", "live-attempt-bootstrap")
                quiz_id = UUID(completed.result["quiz_id"])
                state.quiz_id = str(quiz_id)

            learner_id = await create_synthetic_user(sf, "learner", "Live Test Learner")
            learner = bearer_headers(learner_id, "learner")
            url = f"/api/v1/quizzes/{quiz_id}"

            print("\n1. Trainer reviewing and publishing quiz...")
            response = client.get(url, headers=trainer)
            assert response.status_code == 200, response.text
            question = response.json()["questions"][0]
            question_id = question["id"]
            correct_index = question["correct_index"]

            response = client.post(f"{url}/publish", headers=trainer)
            assert response.status_code == 200, response.text
            assert response.json()["status"] == "published"

            print("\n2. Verifying unenrolled learner is blocked...")
            response = client.post(f"{url}/attempts", headers=learner)
            assert response.status_code == 404, response.text

            print("\n3. Enrolling learner and starting attempt...")
            response = client.post(
                f"/api/v1/courses/{course_id}/enrollments",
                json={"user_ids": [str(learner_id)]},
                headers=trainer,
            )
            assert response.status_code == 201, response.text

            response = client.post(f"{url}/attempts", headers=learner)
            assert response.status_code == 201, response.text
            assert "correct_index" not in response.text
            assert "explanation" not in response.text
            attempt_id = response.json()["id"]
            attempt_url = f"/api/v1/attempts/{attempt_id}"

            print("\n4. Submitting correct answer and verifying score...")
            response = client.put(
                f"{attempt_url}/answers",
                json={
                    "answers": [
                        {"question_id": question_id, "selected_index": correct_index}
                    ]
                },
                headers=learner,
            )
            assert response.status_code == 204, response.text

            response = client.post(f"{attempt_url}/submit", headers=learner)
            assert response.status_code == 200, response.text
            result = response.json()
            assert result["score"] == result["max_score"]
            assert result["max_score"] > 0

            state.learner_id = str(learner_id)
            state.attempt_id = str(attempt_id)
            state.save(state_path)
            print(f"\nSUCCESS: Learner quiz lifecycle passed (score {result['score']}/{result['max_score']}).")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
