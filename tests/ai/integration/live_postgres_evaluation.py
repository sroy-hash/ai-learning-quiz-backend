"""Step 6: Live PostgreSQL evaluation pipeline workflow."""

from __future__ import annotations

import asyncio
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.platform import EvaluationResult, EvaluationRun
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
            trainer_id, course_id, _, _ = await ensure_course_and_document(sf, client, state)
            admin_id = await create_synthetic_user(sf, "admin", "Live Evaluation Admin")
            trainer = bearer_headers(trainer_id, "trainer")
            admin = bearer_headers(admin_id, "admin")

            print("\n1. Creating evaluation cases...")
            cases = [
                {
                    "question": "Which keyword defines a Python function?",
                    "reference_answer": "The def keyword.",
                },
                {
                    "question": "What is the population of Mars?",
                    "reference_answer": "I could not find this in the course material.",
                },
            ]
            for case in cases:
                response = client.post(
                    f"/api/v1/courses/{course_id}/eval-cases",
                    json=case,
                    headers=trainer,
                )
                assert response.status_code == 201, response.text

            print("\n2. Triggering evaluation job...")
            response = client.post(
                f"/api/v1/courses/{course_id}/evaluations",
                json={"config": {"mode": "live"}},
                headers=admin,
            )
            assert response.status_code == 202, response.text
            run_id = UUID(response.json()["evaluation_run_id"])

            print("\n3. Running real AI evaluation job...")
            await claim_and_run_job(sf, "evaluation", "live-evaluation")

            print("\n4. Verifying persisted evaluation results...")
            async with sf() as session:
                run = await session.get(EvaluationRun, run_id)
                assert run is not None and run.status == "completed"
                assert run.metrics is not None
                assert run.metrics.get("error_count") == 0

                results = (
                    await session.execute(
                        select(EvaluationResult).where(EvaluationResult.run_id == run_id)
                    )
                ).scalars().all()
                assert len(results) >= 2
                for result in results:
                    assert result.error is None
                    assert result.answer is not None and result.answer.strip()
                    assert result.contexts is None or isinstance(result.contexts, list)
                    assert isinstance(result.metrics, dict)

            state.save(state_path)
            print("\nSUCCESS: Live evaluation pipeline passed.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
