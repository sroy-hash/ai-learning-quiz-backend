"""Problems found when the team ran this branch against its own data."""

import asyncio
import json
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.ai.assignments import evaluate_assignment_submission
from app.ai.assignments.pipeline import AssignmentRejected, _draft_schema, _off_topic_objectives
from app.ai.assignments.schemas import AssignmentTask, GeneratedAssignment, RubricCriterion
from app.ai.assignments.validation import validate_objective_coverage
from app.ai.quiz.dependencies import SourceChunk
from app.core.config import settings
from app.main import create_app
from app.services.job_handlers import _grading_tasks
from app.worker import process_job
from tests.b2_helpers import _run, client, make_course, make_org  # noqa: F401

RUBRIC = [RubricCriterion(name="Accuracy", description="Correct", max_points=10)]


def _assignment(objective: str, prompt: str) -> GeneratedAssignment:
    task = AssignmentTask(title="Task", prompt=prompt, expected_solution_points=["A full answer"],
                          topic_id=uuid.uuid4(), source_chunk_ids=[uuid.uuid4()])
    return GeneratedAssignment(title="T", instructions="I", difficulty="easy", learning_objectives=[objective],
                               tasks=[task], rubric=RUBRIC)


def test_assignment_with_plain_text_tasks_opens_for_everyone(client) -> None:  # noqa: F811
    org = make_org()
    course, aid = make_course(client, org), uuid.uuid4()
    tasks = ["Draw the architecture", {"title": "Risks", "prompt": "Name two", "expected_solution_points": ["secret"]}]
    _run([(
        "INSERT INTO assignments (id, course_id, title, instructions, tasks, status, created_by) "
        "VALUES (:i, :c, 'Design a RAG system', 'Do it', CAST(:t AS jsonb), 'published', :u)",
        {"i": aid, "c": course, "t": json.dumps(tasks), "u": org["trainer_id"]},
    )])
    learner = client.get(f"/api/v1/assignments/{aid}", headers=org["learner"])
    assert learner.status_code == 200, learner.text
    assert learner.json()["tasks"] == [
        {"title": "Task 1", "prompt": "Draw the architecture"}, {"title": "Risks", "prompt": "Name two"},
    ]
    staff = client.get(f"/api/v1/assignments/{aid}", headers=org["trainer"]).json()["tasks"]
    assert staff[0] == learner.json()["tasks"][0] and staff[1]["expected_solution_points"] == ["secret"]


@pytest.mark.parametrize("stored, expected", [(["Draw the architecture"], "Draw the architecture"), ([], "Do it")])
def test_plain_text_tasks_can_be_graded(stored, expected) -> None:
    class Grader:
        async def generate_structured(self, prompt, schema, *, caller):
            assert expected in prompt
            return schema.model_validate({
                "criterion_scores": [{"criterion_name": "Accuracy", "awarded_points": 7, "max_points": 10,
                                      "rationale": "Good"}],
                "total_points": 7, "max_points": 10, "overall_feedback": "Good",
            })

    assignment = GeneratedAssignment(title="T", instructions="Do it", difficulty="medium", learning_objectives=["x"],
                                     tasks=_grading_tasks(stored, "T", "Do it"), rubric=RUBRIC)
    result, _ = asyncio.run(evaluate_assignment_submission(
        course_id=uuid.uuid4(), assignment_id=uuid.uuid4(), submission_id=uuid.uuid4(), assignment=assignment,
        submission_text="Load balancer, API, vector database.", llm=Grader(),
    ))
    assert result.total_points == 7


def test_objective_check_ignores_everyday_words_but_not_concepts() -> None:
    objective = "Explain how retrieval and generation work together"
    good = _assignment(objective, "Describe how a RAG system retrieves passages and generates an answer from them.")
    assert validate_objective_coverage(good) == []

    off_topic = _assignment(objective, "Describe how a chunk is stored, and make the parts work together.")
    [error] = validate_objective_coverage(off_topic)
    assert "generation, retrieval" in error and "together" not in error.split("missing concepts")[1]
    # Words that only look alike are still different concepts.
    assert validate_objective_coverage(_assignment("Describe internal networks", "Explain the internet and its nets."))


@pytest.mark.parametrize("origin, allowed", [("https://a.test", True), ("https://b.test", True), ("https://evil.test", False)])
def test_a_crash_keeps_cors_headers_and_request_id(monkeypatch, origin, allowed) -> None:
    monkeypatch.setattr(settings, "cors_origin", None)
    monkeypatch.setattr(settings, "cors_origins", "https://a.test,https://b.test")
    app = create_app()

    @app.get("/boom")
    async def boom():
        raise RuntimeError("secret detail")

    answer = TestClient(app, raise_server_exceptions=False).get("/boom", headers={"Origin": origin})
    assert answer.status_code == 500 and "secret" not in answer.text
    assert answer.json()["error"]["code"] == "internal_error"
    assert answer.headers.get_list("access-control-allow-origin") == ([origin] if allowed else [])
    assert len(answer.headers["x-request-id"]) == 36


def test_a_refused_assignment_is_not_run_again_and_says_why(client) -> None:  # noqa: F811
    org = make_org()
    course, job = make_course(client, org), uuid.uuid4()
    _run([(
        "INSERT INTO ai_jobs (id, type, status, payload, course_id, created_by, attempts, max_attempts) "
        "VALUES (:i, 'assignment_generation', 'running', '{}', :c, :u, 1, 3)",
        {"i": job, "c": course, "u": org["trainer_id"]},
    )])

    async def refuse(*_args, **_kwargs):
        raise AssignmentRejected("Reword the objectives. Missing: retrieval")

    async def go() -> None:
        engine = create_async_engine(settings.database_url, poolclass=NullPool)
        await process_job(job, "assignment_generation", {}, org["trainer_id"], handlers={"assignment_generation": refuse},
                          session_factory=async_sessionmaker(engine, expire_on_commit=False))
        await engine.dispose()

    asyncio.run(go())
    shown = client.get(f"/api/v1/jobs/{job}", headers=org["trainer"]).json()
    assert shown["status"] == "failed" and shown["error"] == "Reword the objectives. Missing: retrieval"


def test_the_ai_is_asked_for_exactly_the_wanted_number_of_tasks() -> None:
    tasks = _draft_schema(2).model_json_schema()["properties"]["tasks"]
    assert tasks["minItems"] == tasks["maxItems"] == 2


@pytest.mark.parametrize("verdict, off_topic", [("no", True), ("yes", False)])
def test_the_subject_decides_when_goal_and_material_share_no_word(verdict, off_topic) -> None:
    asked = []

    class Judge:
        async def generate_structured(self, prompt, schema, *, caller):
            asked.append(prompt)
            return schema.model_validate({"material_topic": "Search", "related": verdict})

    chunk = SourceChunk(chunk_id=uuid.uuid4(), topic_id=uuid.uuid4(), document_name="a.md",
                        content="Search finds the passages.")
    goals = ["Explain Python decorators", "Explain search", "Demonstrate understanding."]
    assert asyncio.run(_off_topic_objectives(goals, [chunk], Judge())) == (goals[:1] if off_topic else [])
    assert len(asked) == 1  # shared words, or no concept word at all, cost no AI call
