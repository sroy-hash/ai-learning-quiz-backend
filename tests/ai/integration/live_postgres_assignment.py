"""Step 4: Live PostgreSQL assignment generation and task-relevant AI grading workflow.

Verifies both:
- A relevant submission earns positive score(s) with non-empty justification.
- An irrelevant submission scores strictly lower than the relevant submission.
"""

from __future__ import annotations

import asyncio
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.assignments import Assignment, AssignmentCriterion, Submission, SubmissionScore
from tests.ai.integration.live_postgres_common import (
    LiveFixtureState,
    bearer_headers,
    claim_and_run_job,
    create_synthetic_user,
    ensure_course_and_document,
    ensure_enrolled_learner,
    prepare_runtime,
    state_path_from_env,
)


async def _submit_and_grade(
    client: TestClient,
    sf,
    url: str,
    learner_headers: dict[str, str],
    text_answer: str,
    expected_criteria_count: int,
) -> tuple[UUID, list[SubmissionScore], float]:
    response = client.post(
        f"{url}/submissions",
        json={"text_answer": text_answer},
        headers=learner_headers,
    )
    assert response.status_code == 202, response.text
    submission_id = UUID(response.json()["submission_id"])

    await claim_and_run_job(sf, "grading", "live-assignment-grading")

    async with sf() as session:
        submission = await session.get(Submission, submission_id)
        assert submission is not None and submission.status == "ai_graded"
        scores = (
            await session.execute(
                select(SubmissionScore).where(SubmissionScore.submission_id == submission_id)
            )
        ).scalars().all()
        assert len(scores) == expected_criteria_count
        for score in scores:
            assert score.ai_score is not None
            assert score.final_score is None
            assert score.ai_justification and score.ai_justification.strip()
        total = sum(float(s.ai_score) for s in scores)
        return submission_id, list(scores), total


async def main() -> None:
    engine, sf = prepare_runtime()
    state_path = state_path_from_env()
    state = LiveFixtureState.load(state_path)

    try:
        with TestClient(app) as client:
            trainer_id, course_id, topic_id, _ = await ensure_course_and_document(sf, client, state)
            learner_id = await ensure_enrolled_learner(sf, client, state, course_id, trainer_id)
            trainer = bearer_headers(trainer_id, "trainer")
            learner = bearer_headers(learner_id, "learner")

            print("\n1. Generating assignment...")
            response = client.post(
                f"/api/v1/courses/{course_id}/assignments/generate",
                json={
                    "topic_ids": [str(topic_id)],
                    "task_count": 1,
                    "difficulty": "easy",
                    "learning_objectives": ["Explain the Python def keyword."],
                },
                headers=trainer,
            )
            assert response.status_code == 202, response.text
            completed = await claim_and_run_job(sf, "assignment_generation", "live-assignment")
            assignment_id = UUID(completed.result["assignment_id"])

            async with sf() as session:
                assignment = await session.get(Assignment, assignment_id)
                assert assignment is not None and assignment.status == "draft"
                assert len(assignment.tasks) == 1
                criteria = (
                    await session.execute(
                        select(AssignmentCriterion).where(
                            AssignmentCriterion.assignment_id == assignment_id
                        )
                    )
                ).scalars().all()
                assert len(criteria) > 0
                max_total = sum(float(c.max_marks) for c in criteria)

            print("\n2. Publishing assignment and verifying learner redaction...")
            url = f"/api/v1/assignments/{assignment_id}"
            response = client.post(f"{url}/publish", headers=trainer)
            assert response.status_code == 200, response.text

            response = client.get(url, headers=learner)
            assert response.status_code == 200, response.text
            assert "model_answer" not in response.json()
            assert "criteria" not in response.json()

            print("\n3. Grading relevant submission...")
            submission_id, relevant_scores, relevant_total = await _submit_and_grade(
                client,
                sf,
                url,
                learner,
                (
                    "The def keyword defines a function in Python. "
                    "Functions encapsulate reusable instructions and can use the return keyword "
                    "to send a value back to the caller. Example:\n"
                    "def add(a, b):\n"
                    "    return a + b"
                ),
                len(criteria),
            )
            assert relevant_total > 0, (
                f"Expected positive score for relevant answer, got {relevant_total}/{max_total}"
            )
            assert all(float(s.ai_score) <= max_total for s in relevant_scores)
            print(f"Relevant submission score: {relevant_total:.2f}/{max_total:.2f}")

            print("\n4. Grading irrelevant submission from a second learner to verify task relevance...")
            learner2_id = await create_synthetic_user(sf, "learner", "Live Test Learner 2")
            enroll_resp = client.post(
                f"/api/v1/courses/{course_id}/enrollments",
                json={"user_ids": [str(learner2_id)]},
                headers=trainer,
            )
            assert enroll_resp.status_code == 201, enroll_resp.text
            learner2 = bearer_headers(learner2_id, "learner")

            _, _, irrelevant_total = await _submit_and_grade(
                client,
                sf,
                url,
                learner2,
                "My favorite meal is tomato soup with toasted sourdough bread.",
                len(criteria),
            )
            print(f"Irrelevant submission score: {irrelevant_total:.2f}/{max_total:.2f}")
            assert irrelevant_total < relevant_total, (
                f"AI grading failed task-relevance check: irrelevant={irrelevant_total} "
                f">= relevant={relevant_total}"
            )

            state.assignment_id = str(assignment_id)
            state.submission_id = str(submission_id)
            state.save(state_path)
            print("\nSUCCESS: Assignment generation and task-relevant AI grading passed.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
