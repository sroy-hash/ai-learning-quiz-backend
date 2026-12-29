"""Writing assignments by hand, editing tasks, and handing work in again."""

import asyncio
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.ai.assignments.schemas import AssignmentTask
from app.ai.errors import JobRefused
from app.core.config import settings
from app.models.assignments import Assignment
from app.services.job_handlers import build_default_handlers
from tests.b2_helpers import _run, client, make_course, make_org  # noqa: F401

V1 = "/api/v1"
BODY = {
    "title": "Lists",
    "instructions": "Answer in a few sentences.",
    "tasks": [{"title": "Slicing", "prompt": "Explain a[1:3]."}],
    "criteria": [{"name": "Correct", "max_marks": 10}],
}


def _create(client, a, **changes) -> tuple[str, str]:  # noqa: F811
    course = make_course(client, a)
    made = client.post(f"{V1}/courses/{course}/assignments", json=BODY | changes, headers=a["trainer"])
    assert made.status_code == 201, made.text
    return course, f"{V1}/assignments/{made.json()['id']}"


def test_an_assignment_can_be_written_by_hand(client) -> None:  # noqa: F811
    a, other = make_org(), make_org()
    course, url = _create(client, a)
    h = a["trainer"]
    assert client.post(f"{V1}/courses/{course}/assignments", json=BODY, headers=a["learner"]).status_code == 403
    assert client.post(f"{V1}/courses/{course}/assignments", json=BODY, headers=other["trainer"]).status_code == 403
    tasks = [{"title": "Slicing", "prompt": "Explain a[::2].", "expected_solution_points": ["every second"]}]
    changed = client.patch(url, json={"tasks": tasks}, headers=h)
    assert changed.json()["tasks"] == [tasks[0] | {"source_chunk_ids": []}]
    assert client.post(f"{url}/publish", headers=h).status_code == 200
    assert client.patch(url, json={"tasks": []}, headers=h).status_code == 409
    seen = client.get(url, headers=a["learner"])
    assert "every second" not in seen.text and seen.json()["tasks"][0]["prompt"] == "Explain a[::2]."


def test_publishing_a_past_due_date_is_refused(client) -> None:  # noqa: F811
    a = make_org()
    _, url = _create(client, a, due_at="2020-01-01T00:00:00Z")
    refused = client.post(f"{url}/publish", headers=a["trainer"])
    assert refused.status_code == 409 and "due date" in refused.json()["error"]["message"]


def test_work_can_be_replaced_until_it_is_graded_or_due(client) -> None:  # noqa: F811
    a = make_org()
    _, url = _create(client, a)
    h, me = a["trainer"], a["learner"]
    client.post(f"{url}/publish", headers=h)

    def send(text: str):
        return client.post(f"{url}/submissions", json={"text_answer": text}, headers=me)

    first = send("One").json()
    sid = uuid.UUID(first["submission_id"])
    criterion = client.get(url, headers=h).json()["criteria"][0]["id"]
    _run(
        [
            ("UPDATE submissions SET status = 'ai_graded', ai_grade = '{}' WHERE id = :i", {"i": sid}),
            (
                "INSERT INTO submission_scores (submission_id, assignment_id, criterion_id, ai_score) "
                "SELECT id, assignment_id, :c, 5 FROM submissions WHERE id = :i",
                {"i": sid, "c": uuid.UUID(criterion)},
            ),
        ]
    )
    assert client.get(f"{url}/my-submission", headers=me).json()["can_replace"] is True
    row_before = client.get(f"{url}/submissions", headers=h).json()["items"][0]
    assert send("Two").json()["submission_id"] == str(sid)
    row = client.get(f"{url}/submissions", headers=h).json()["items"][0]
    assert (row["text_answer"], row["status"], row["ai_grade"], row["scores"]) == ("Two", "submitted", None, [])

    # The job of the first version is still in the queue: it must not grade the new text.
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    handlers = build_default_handlers(session_factory=async_sessionmaker(engine, expire_on_commit=False))
    payload = {"assignment_id": url.rsplit("/", 1)[1], "submission_id": str(sid), "submission_text": "One"}
    assert asyncio.run(handlers["grading"](payload, None, None)) == {"feedback_id": None, "replaced": True}

    client.patch(url, json={"due_at": "2020-01-01T00:00:00Z"}, headers=h)
    assert send("Three").status_code == 409
    client.patch(url, json={"due_at": None}, headers=h)
    grade = {"scores": [{"criterion_id": criterion, "final_score": 7}]}
    # The trainer still has the first version open: marks for it must not land on the second one.
    old = client.patch(f"{V1}/submissions/{sid}/grade", json=grade | {"submitted_at": row_before["submitted_at"]}, headers=h)
    assert (old.status_code, "replaced" in old.json()["error"]["message"]) == (409, True)
    now = client.get(f"{url}/submissions", headers=h).json()["items"][0]["submitted_at"]
    marked = client.patch(f"{V1}/submissions/{sid}/grade", json=grade | {"submitted_at": now}, headers=h)
    assert marked.status_code == 200
    assert send("Four").status_code == 409
    assert client.get(f"{url}/my-submission", headers=me).json()["can_replace"] is False


class _Writer:
    """Repeats the other task first, then writes a new one."""

    def __init__(self, chunk: uuid.UUID, topic: str) -> None:
        self.prompts: list[str] = []
        self.source = {"topic_id": topic, "source_chunk_ids": [str(chunk)], "expected_solution_points": ["order"]}

    async def generate_structured(self, prompt, schema, *, caller):
        self.prompts.append(prompt)
        title = "Slicing" if len(self.prompts) == 1 else "Keeping order"
        return AssignmentTask(title=title, prompt=f"Describe {title} of lists.", **self.source)


def test_one_task_is_rewritten(client) -> None:  # noqa: F811
    a = make_org()
    tasks = [BODY["tasks"][0], {"title": "Old", "prompt": "Old prompt", "max_marks": 4}]
    course, url = _create(client, a, tasks=tasks)
    h, chunk, document = a["trainer"], uuid.uuid4(), uuid.uuid4()
    _run(
        [
            (
                "INSERT INTO documents (id, course_id, filename, mime_type, size_bytes, storage_path, content_hash, "
                "status) VALUES (:i, :c, 'a.txt', 'text/plain', 9, :s, 'a', 'ready')",
                {"i": document, "s": document.hex, "c": uuid.UUID(course)},
            ),
            (
                "INSERT INTO document_chunks (id, document_id, course_id, chunk_index, content, token_count, embedding) "
                "VALUES (:k, :i, :c, 0, 'Lists keep their order.', 5, CAST(:e AS vector))",
                {"k": chunk, "i": document, "c": uuid.UUID(course), "e": str([0.1] * 1536)},
            ),
        ]
    )
    assert client.post(f"{url}/tasks/3/regenerate", headers=h).status_code == 404
    assert client.post(f"{url}/tasks/2/regenerate", json={"hint": "about order"}, headers=h).status_code == 202

    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    writer = _Writer(chunk, course)
    handlers = build_default_handlers(session_factory=sf, assignment_llm_factory=lambda _: writer)
    assignment_id = url.rsplit("/", 1)[1]
    payload = {"assignment_id": assignment_id, "task_number": 2, "hint": "about order"}
    asyncio.run(handlers["assignment_generation"](payload, a["trainer_id"], None))
    assert len(writer.prompts) == 2 and "about order" in writer.prompts[0]

    async def stored() -> list[dict]:
        async with sf() as session:
            return await session.scalar(select(Assignment.tasks).where(Assignment.id == uuid.UUID(assignment_id)))

    kept, new = asyncio.run(stored())
    assert kept["prompt"] == "Explain a[1:3]."
    assert (new["title"], new["max_marks"]) == ("Keeping order", 4)
    with pytest.raises(JobRefused, match="no longer in the assignment"):
        asyncio.run(handlers["assignment_generation"](payload | {"task_number": 9}, a["trainer_id"], None))
