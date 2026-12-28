"""Trainer isolation, topic/course deletion, learner grades and saved AI usage, on a real database."""

import asyncio
import time
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.ai.llm.schemas import EmbeddingResult
from app.ai.llm.usage import record_usage
from app.core.config import settings
from app.core.security import create_access_token
from app.models.content import EMBEDDING_DIM
from app.services.usage import close_usage_sink, flush_usage, install_usage_sink
from app.worker import process_job
from tests import b2_helpers
from tests.b2_helpers import _run, client, make_course, make_org, make_quiz  # noqa: F401


def _rows(sql: str, params: dict) -> list:
    async def go() -> list:
        engine = create_async_engine(settings.database_url, poolclass=NullPool)
        try:
            async with engine.connect() as conn:
                return list((await conn.execute(text(sql), params)).all())
        finally:
            await engine.dispose()

    return asyncio.run(go())


def _admin() -> dict:
    uid = uuid.uuid4()
    _run([("INSERT INTO users (id,email,password_hash,full_name,role) VALUES (:i,:e,'x','T','admin')",
           {"i": uid, "e": f"{uid.hex}@example.com"})])
    b2_helpers._created_users.append(uid)
    return {"Authorization": f"Bearer {create_access_token(uid, 'admin')}"}


def _topic(client, course: str, headers: dict, title: str = "Basics") -> str:  # noqa: F811
    resp = client.post(f"/api/v1/courses/{course}/topics", json={"title": title}, headers=headers)
    return resp.json()["id"]


def _mcq(topic: str) -> dict:
    return {"type": "mcq", "text": "2+2?", "topic_id": topic, "options": ["1", "2", "3", "4"], "correct_index": 3}


def test_trainer_cannot_touch_another_trainers_content(client) -> None:  # noqa: F811
    owner, other = make_org(), make_org()["trainer"]
    course = make_course(client, owner)
    topic = _topic(client, course, owner["trainer"])
    quiz_id = make_quiz(course, owner)
    quiz = f"/api/v1/quizzes/{quiz_id}"
    question = client.post(f"{quiz}/questions", json=_mcq(topic), headers=owner["trainer"]).json()["id"]

    draft_calls = [
        ("PATCH", f"/api/v1/topics/{topic}", {"title": "hacked"}),
        ("DELETE", f"/api/v1/topics/{topic}", None),
        ("GET", quiz, None),
        ("GET", f"{quiz}/export", None),
        ("GET", f"{quiz}/attempts", None),
        ("PUT", quiz, {"title": "hacked"}),
        ("POST", f"{quiz}/questions", _mcq(topic)),
        ("PUT", f"{quiz}/questions/{question}", _mcq(topic)),
        ("DELETE", f"{quiz}/questions/{question}", None),
        ("POST", f"{quiz}/questions/{question}/regenerate", {}),
        ("POST", f"{quiz}/publish", None),
        ("DELETE", quiz, None),
    ]
    for method, url, body in draft_calls:
        assert client.request(method, url, json=body, headers=other).status_code == 403, (method, url)

    assert client.post(f"{quiz}/publish", headers=owner["trainer"]).status_code == 200
    assert client.post(f"{quiz}/unpublish", headers=other).status_code == 403
    attempt = client.post(f"{quiz}/attempts", headers=owner["learner"]).json()["id"]
    assert client.get(f"/api/v1/attempts/{attempt}", headers=other).status_code == 403

    # The owner, an admin and the learner keep their access.
    for headers in (owner["trainer"], _admin()):
        assert client.get(quiz, headers=headers).status_code == 200
        assert client.get(f"/api/v1/attempts/{attempt}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/attempts/{attempt}", headers=owner["learner"]).status_code == 200


def test_deleting_topic_keeps_its_content_and_course_delete_removes_everything(client) -> None:  # noqa: F811
    a = make_org()
    h = a["trainer"]
    course = make_course(client, a)
    gone, kept = _topic(client, course, h, "Gone"), _topic(client, course, h, "Kept")
    quiz = f"/api/v1/quizzes/{make_quiz(course, a)}"
    q1 = client.post(f"{quiz}/questions", json=_mcq(gone), headers=h).json()["id"]
    q2 = client.post(f"{quiz}/questions", json=_mcq(kept) | {"text": "3+1?"}, headers=h).json()["id"]
    doc = client.post(
        f"/api/v1/courses/{course}/documents", files={"file": ("n.md", b"# notes")}, data={"topic_id": gone}, headers=h
    ).json()["document"]["id"]

    assert client.delete(f"/api/v1/topics/{gone}", headers=h).status_code == 204
    topics = {q["id"]: q["topic_id"] for q in client.get(quiz, headers=h).json()["questions"]}
    assert topics == {q1: None, q2: kept}
    assert client.get(f"/api/v1/documents/{doc}", headers=h).json()["topic_id"] is None

    client.post(f"{quiz}/publish", headers=h)
    attempt = f"/api/v1/attempts/{client.post(f'{quiz}/attempts', headers=a['learner']).json()['id']}"
    answers = {"answers": [{"question_id": q2, "selected_index": 3}]}
    assert client.put(f"{attempt}/answers", json=answers, headers=a["learner"]).status_code == 204
    assert client.post(f"{attempt}/submit", headers=a["learner"]).status_code == 200

    assert client.delete(f"/api/v1/courses/{course}", headers=h).status_code == 204
    for table in ("quizzes", "questions", "topics", "documents", "enrollments"):
        assert _rows(f"SELECT 1 FROM {table} WHERE course_id = :c", {"c": course}) == []


def test_learner_sees_marks_only_after_trainer_finalises(client) -> None:  # noqa: F811
    a = make_org()
    course = make_course(client, a)
    aid, c1, c2 = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    crit = "INSERT INTO assignment_criteria (id, assignment_id, position, name, max_marks) VALUES (:i, :a, :p, :n, :m)"
    _run([
        ("INSERT INTO assignments (id, course_id, title, instructions, tasks, status, created_by) "
         "VALUES (:i, :c, 'Essay', 'Write', '[]', 'draft', :u)", {"i": aid, "c": course, "u": a["trainer_id"]}),
        (crit, {"i": c1, "a": aid, "p": 1, "n": "Clarity", "m": 4}),
        (crit, {"i": c2, "a": aid, "p": 2, "n": "Depth", "m": 6}),
    ])
    base = f"/api/v1/assignments/{aid}"
    assert client.post(f"{base}/publish", headers=a["trainer"]).status_code == 200
    mine = f"{base}/my-submission"
    assert client.get(mine, headers=a["learner"]).status_code == 404
    sub = client.post(f"{base}/submissions", json={"text_answer": "My essay"}, headers=a["learner"]).json()
    _run([("UPDATE submissions SET status = 'ai_graded', ai_grade = '{\"total_points\": 9}' WHERE id = :i",
           {"i": sub["submission_id"]})])

    waiting = client.get(mine, headers=a["learner"])
    assert waiting.status_code == 200, waiting.text
    assert waiting.json()["status"] == "submitted" and waiting.json()["final_marks"] is None
    assert "ai_" not in waiting.text and waiting.json()["criteria"] == []

    scores = [
        {"criterion_id": str(c1), "final_score": 3, "comment": "Clear"},
        {"criterion_id": str(c2), "final_score": 5},
    ]
    grade = {"scores": scores, "feedback": "Good work"}
    url = f"/api/v1/submissions/{sub['submission_id']}/grade"
    assert client.patch(url, json=grade, headers=a["trainer"]).status_code == 200
    done = client.get(mine, headers=a["learner"]).json()
    assert (done["status"], done["final_marks"], done["max_marks"], done["feedback"]) == ("graded", 8, 10, "Good work")
    assert [(c["name"], c["final_score"], c["max_marks"], c["comment"]) for c in done["criteria"]] == [
        ("Clarity", 3, 4, "Clear"), ("Depth", 5, 6, None),
    ]
    assert client.get(mine, headers=a["learner2"]).status_code == 404
    assert client.get(mine, headers=a["trainer"]).status_code == 403


def test_api_ai_calls_are_saved_with_user_and_course(client, monkeypatch) -> None:  # noqa: F811
    class FakeAdapter:
        async def embed(self, texts, *, model):
            return EmbeddingResult(
                vectors=[[0.1] * EMBEDDING_DIM for _ in texts], model=model, prompt_tokens=7, duration_ms=5
            )

    monkeypatch.setattr("app.ai.llm.client._get_adapter", lambda *_: FakeAdapter())
    a = make_org()
    course = make_course(client, a)
    found = client.post(f"/api/v1/courses/{course}/search", json={"query": "lists"}, headers=a["trainer"])
    assert found.status_code == 200, found.text
    sql = "SELECT kind, input_tokens, course_id, job_id FROM usage_events WHERE user_id = :u"
    for _ in range(40):  # saved in the background, just after the response
        if rows := _rows(sql, {"u": a["trainer_id"]}):
            break
        time.sleep(0.05)
    assert [tuple(r) for r in rows] == [("embedding", 7, uuid.UUID(course), None)]
    usage = client.get("/api/v1/analytics/usage", headers=_admin()).json()
    assert next(u for u in usage["by_kind"] if u["kind"] == "embedding")["input_tokens"] >= 7


def test_worker_ai_calls_are_saved_with_job_and_failures_do_not_break_it() -> None:
    a = make_org()
    job = uuid.uuid4()
    _run([("INSERT INTO ai_jobs (id, type, status, payload, created_by, started_at) "
           "VALUES (:i, 'quiz_generation', 'running', '{}', :u, now())", {"i": job, "u": a["trainer_id"]})])

    async def handler(payload, created_by, job_id):
        record_usage(call_type="chat", model="m", prompt_tokens=11, completion_tokens=3, duration_ms=9,
                     caller="quiz_generation")
        record_usage(call_type="chat", model="m", duration_ms=0, caller="quiz_generation", success=False, error="X")
        # Unknown course: saving this one fails on its foreign key and must only be logged.
        record_usage(call_type="chat", model="m", duration_ms=1, caller="tutor", course_id=str(uuid.uuid4()))
        return {}

    async def go() -> None:
        engine = create_async_engine(settings.database_url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        install_usage_sink(factory)
        try:
            await process_job(job, "quiz_generation", {}, a["trainer_id"], session_factory=factory,
                              handlers={"quiz_generation": handler})
            await flush_usage()
        finally:
            await close_usage_sink()
            await engine.dispose()

    asyncio.run(go())
    rows = _rows("SELECT kind, input_tokens, output_tokens, user_id FROM usage_events WHERE job_id = :j", {"j": job})
    status = _rows("SELECT status FROM ai_jobs WHERE id = :j", {"j": job})
    _run([("DELETE FROM usage_events WHERE job_id = :j", {"j": job}), ("DELETE FROM ai_jobs WHERE id = :j", {"j": job}),
          ("DELETE FROM users WHERE id = ANY(:u)", {"u": [a["trainer_id"], a["learner_id"], a["learner2_id"]]})])
    for uid in (a["trainer_id"], a["learner_id"], a["learner2_id"]):
        b2_helpers._created_users.remove(uid)
    assert [tuple(r) for r in rows] == [("quiz_generation", 11, 3, a["trainer_id"])]
    assert status[0][0] == "succeeded"
