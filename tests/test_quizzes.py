import asyncio
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from tests.b2_helpers import _run, client, make_course, make_org, make_quiz  # noqa: F401

MCQ = {"type": "mcq", "text": "2+2?", "options": ["1", "2", "3", "4"], "correct_index": 3}


def _payload(job_id: str) -> dict:
    async def go() -> dict:
        engine = create_async_engine(settings.database_url, poolclass=NullPool)
        try:
            async with engine.connect() as conn:
                return await conn.scalar(text("SELECT payload FROM ai_jobs WHERE id = :i"), {"i": uuid.UUID(job_id)})
        finally:
            await engine.dispose()

    return asyncio.run(go())


def test_edit_publish_export(client) -> None:  # noqa: F811
    a = make_org()
    cid = make_course(client, a)
    qid = make_quiz(cid, a)
    url, h = f"/api/v1/quizzes/{qid}", a["trainer"]

    assert client.post(f"{url}/publish", headers=h).status_code == 422  # no questions
    bad = MCQ | {"options": ["1", "1", "2", "3"]}
    assert client.post(f"{url}/questions", json=bad, headers=h).status_code == 422
    q = client.post(f"{url}/questions", json=MCQ, headers=h)
    assert q.status_code == 201, q.text
    one = f"{url}/questions/{q.json()['id']}"
    assert client.put(one, json=MCQ | {"text": "Two plus two?"}, headers=h).status_code == 200
    assert client.post(f"{one}/regenerate", headers=h).status_code == 202
    assert client.put(url, json={"title": "Maths"}, headers=h).json()["title"] == "Maths"
    listing = f"/api/v1/courses/{cid}/quizzes"
    assert client.get(listing, headers=a["learner"]).json()["total"] == 0
    assert client.post(f"{url}/publish", headers=h).status_code == 200
    assert client.get(listing, headers=a["learner"]).json()["total"] == 1
    assert client.put(url, json={"title": "no"}, headers=h).status_code == 409
    assert client.get(url, headers=a["learner"]).status_code == 403
    assert "Two plus two?" in client.get(f"{url}/export", headers=h).text
    assert client.post(f"{url}/unpublish", headers=h).status_code == 200


def test_generate_request(client) -> None:  # noqa: F811
    a = make_org()
    cid = make_course(client, a)
    h = a["trainer"]
    tid = client.post(f"/api/v1/courses/{cid}/topics", json={"title": "T"}, headers=h).json()["id"]
    body = {"topic_ids": [tid], "question_counts": {"mcq": 3}}
    assert client.post(f"/api/v1/courses/{cid}/quizzes/generate", json=body, headers=h).status_code == 202


def test_order_copy_and_lock(client) -> None:  # noqa: F811
    a = make_org()
    cid = make_course(client, a)
    url, h, me = f"/api/v1/quizzes/{make_quiz(cid, a)}", a["trainer"], a["learner"]
    ids = [client.post(f"{url}/questions", json=MCQ | {"text": t}, headers=h).json()["id"] for t in "abc"]

    def texts(path: str = url) -> list[str]:
        return [q["text"] for q in client.get(path, headers=h).json()["questions"]]

    assert client.post(f"{url}/questions/reorder", json={"question_ids": ids[:2]}, headers=h).status_code == 409
    order = {"question_ids": [ids[2], ids[0], ids[1]]}
    assert client.post(f"{url}/questions/reorder", json=order, headers=h).status_code == 200
    assert texts() == ["c", "a", "b"]
    assert client.delete(f"{url}/questions/{ids[0]}", headers=h).status_code == 204
    assert [q["position"] for q in client.get(url, headers=h).json()["questions"]] == [1, 2]

    client.post(f"{url}/publish", headers=h)
    copy = client.post(f"{url}/duplicate", headers=h)
    assert copy.status_code == 201, copy.text
    assert (copy.json()["title"], copy.json()["status"], copy.json()["locked"]) == ("Q (copy)", "draft", False)
    assert texts(f"/api/v1/quizzes/{copy.json()['id']}") == ["c", "b"]

    # Once a learner has started, the wording can still be corrected, but nothing that changes a score.
    assert client.post(f"{url}/attempts", headers=me).status_code == 201
    unpublished = client.post(f"{url}/unpublish", headers=h)
    assert unpublished.status_code == 200 and unpublished.json()["locked"] is True
    one = f"{url}/questions/{ids[1]}"
    assert client.put(one, json=MCQ | {"text": "b, corrected"}, headers=h).status_code == 200
    for change in ({"correct_index": 1}, {"points": 2}, {"options": ["4", "2", "3", "1"]}):
        refused = client.put(one, json=MCQ | change, headers=h)
        assert refused.status_code == 409 and "Duplicate" in refused.json()["error"]["message"]
    assert client.delete(one, headers=h).status_code == 409
    assert client.post(f"{url}/questions", json=MCQ, headers=h).status_code == 409
    assert client.post(f"{one}/regenerate", headers=h).status_code == 409
    assert client.post(f"{url}/publish", headers=h).status_code == 200


def test_publish_names_the_problem(client) -> None:  # noqa: F811
    a = make_org()
    cid = make_course(client, a)
    quiz_id = make_quiz(cid, a)
    url, h = f"/api/v1/quizzes/{quiz_id}", a["trainer"]
    blank = {"type": "fill_blank", "text": "No gap here", "accepted_answers": ["x"]}
    assert client.post(f"{url}/questions", json=blank, headers=h).status_code == 422
    client.post(f"{url}/questions", json=MCQ, headers=h)
    good = blank | {"text": "One ____ here"}
    question = client.post(f"{url}/questions", json=good, headers=h).json()["id"]
    _run([("UPDATE questions SET text = 'No gap here' WHERE id = :i", {"i": uuid.UUID(question)})])
    refused = client.post(f"{url}/publish", headers=h).json()["error"]
    assert [d["message"] for d in refused["details"]] == [
        "Question 2: The sentence needs exactly one gap, written as ____"
    ]
    client.put(f"{url}/questions/{question}", json=good, headers=h)
    client.put(url, json={"title": "Q", "due_at": "2020-01-01T00:00:00Z"}, headers=h)
    assert "due date" in client.post(f"{url}/publish", headers=h).json()["error"]["message"]


def test_no_topic_means_all_material(client) -> None:  # noqa: F811
    a = make_org()
    cid = make_course(client, a)
    h, url = a["trainer"], f"/api/v1/courses/{cid}/quizzes/generate"
    tid = client.post(f"/api/v1/courses/{cid}/topics", json={"title": "T"}, headers=h).json()["id"]
    body = {"question_counts": {"mcq": 3}, "title": "Week 1"}
    job = client.post(url, json=body, headers=h)
    assert job.status_code == 202, job.text
    assert _payload(job.json()["id"])["topic_ids"] == [tid, cid]
    assert client.post(url, json=body | {"document_ids": [str(uuid.uuid4())]}, headers=h).status_code == 422


def test_export_as_json(client) -> None:  # noqa: F811
    a = make_org()
    url, h = f"/api/v1/quizzes/{make_quiz(make_course(client, a), a)}", a["trainer"]
    client.post(f"{url}/questions", json=MCQ, headers=h)
    file = client.get(f"{url}/export?format=json", headers=h)
    assert file.status_code == 200 and file.json()["questions"][0]["text"] == "2+2?"
    assert file.headers["content-disposition"].endswith('.json"')


def test_all_material_includes_files_without_a_topic(client) -> None:  # noqa: F811
    from app.ai.mcp_server.backend_adapters import SQLTopicChunkRepository

    a = make_org()
    course = uuid.UUID(make_course(client, a))
    documents = [uuid.uuid4(), uuid.uuid4()]
    for number, document in enumerate(documents):
        _run(
            [
                (
                    "INSERT INTO documents (id, course_id, filename, mime_type, size_bytes, storage_path, content_hash, "
                    "status) VALUES (:i, :c, :n, 'text/plain', 9, :s, :n, 'ready')",
                    {"i": document, "c": course, "n": f"{number}.txt", "s": document.hex},
                ),
                (
                    "INSERT INTO document_chunks (document_id, course_id, chunk_index, content, token_count, embedding) "
                    "VALUES (:i, :c, 0, 'Lists keep their order.', 5, CAST(:e AS vector))",
                    {"i": document, "c": course, "e": str([0.1] * 1536)},
                ),
            ]
        )

    async def names(only: list[uuid.UUID]) -> list[str]:
        engine = create_async_engine(settings.database_url, poolclass=NullPool)
        try:
            async with AsyncSession(engine) as session:
                repo = SQLTopicChunkRepository(session, only)
                rows = await repo.get_chunks_for_topics(course_id=course, topic_ids=[course])
                return sorted(r.document_name for r in rows)
        finally:
            await engine.dispose()

    assert asyncio.run(names([])) == ["0.txt", "1.txt"]
    assert asyncio.run(names(documents[1:])) == ["1.txt"]
