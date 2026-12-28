"""GET /workspace: one request with every list the user may see, and nothing more."""

import uuid

from tests.b2_helpers import _run, client, make_course, make_org, make_quiz  # noqa: F401
from tests.test_audit_fixes import V1, _assignment, _submit


def _get(client, headers: dict) -> dict:  # noqa: F811
    resp = client.get(f"{V1}/workspace", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_trainer_sees_counts_and_learner_work(client) -> None:  # noqa: F811
    a = make_org()
    course = make_course(client, a)
    topic = client.post(f"{V1}/courses/{course}/topics", json={"title": "Loops"}, headers=a["trainer"]).json()["id"]
    quiz = make_quiz(course, a)
    question = {"type": "mcq", "text": "2+2?", "options": ["1", "2", "3", "4"], "correct_index": 3, "topic_id": topic}
    qid = client.post(f"{V1}/quizzes/{quiz}/questions", json=question, headers=a["trainer"]).json()["id"]
    assert client.post(f"{V1}/quizzes/{quiz}/publish", headers=a["trainer"]).status_code == 200
    attempt = client.post(f"{V1}/quizzes/{quiz}/attempts", headers=a["learner"]).json()["id"]
    answer = {"answers": [{"question_id": qid, "selected_index": 3}]}
    client.put(f"{V1}/attempts/{attempt}/answers", json=answer, headers=a["learner"])

    open_attempt = _get(client, a["learner"])["attempts"][0]
    counts = (open_attempt["status"], open_attempt["answered_count"], open_attempt["correct_count"])
    assert counts == ("in_progress", 1, 0)

    client.post(f"{V1}/attempts/{attempt}/submit", headers=a["learner"])
    data = _get(client, a["trainer"])
    assert [c["id"] for c in data["courses"]] == [course]
    assert data["courses"][0]["enrolled_user_ids"] == [str(a["learner_id"])]
    assert data["topics"][0]["question_count"] == 1
    assert data["quizzes"][0]["question_count"] == 1
    assert (data["attempts"][0]["correct_count"], data["attempts"][0]["score"]) == (1, 1)
    assert data["topic_accuracy"] == [
        {"topic_id": topic, "course_id": course, "title": "Loops", "answered": 1, "correct": 1}
    ]

    url = f"{V1}/analytics/courses/{course}/learners/{a['learner_id']}"
    one = client.get(url, headers=a["trainer"]).json()
    assert (one["attempts"][0]["correct_count"], one["topics"][0]["correct"]) == (1, 1)
    assert client.get(url, headers=a["learner"]).status_code == 403
    assert client.get(url, headers=make_org()["trainer"]).status_code == 403
    assert client.get(f"{V1}/analytics/courses/{course}/learners/{uuid.uuid4()}", headers=a["trainer"]).status_code == 404


def test_learner_sees_only_their_own_published_work(client) -> None:  # noqa: F811
    a = make_org()
    course = make_course(client, a)
    client.post(f"{V1}/courses/{course}/enrollments", json={"user_ids": [str(a["learner2_id"])]}, headers=a["trainer"])
    make_quiz(course, a)  # a draft
    aid, (c1, _) = _assignment(course, a)
    mine = _submit(client, aid, a["learner"])["submission_id"]
    other = _submit(client, aid, a["learner2"])["submission_id"]
    _run([("INSERT INTO submission_scores (submission_id, assignment_id, criterion_id, ai_score) "
           "VALUES (:s, :a, :c, 4)",
           {"s": mine, "a": aid, "c": c1}),
          ("UPDATE submissions SET status = 'ai_graded' WHERE id = :s", {"s": mine})])

    data = _get(client, a["learner"])
    assert data["quizzes"] == [] and data["documents"] == []
    assert data["courses"][0]["enrolled_user_ids"] == [] and data["courses"][0]["enrollment_count"] == 2
    assert data["assignments"][0]["total_marks"] == 10
    [row] = data["submissions"]
    assert (row["id"], row["status"], row["ai_marks"], row["final_marks"]) == (mine, "submitted", None, None)

    staff = {s["id"]: s for s in _get(client, a["trainer"])["submissions"]}
    assert set(staff) == {mine, other} and staff[mine]["ai_marks"] == 4


def test_no_courses_and_other_trainers(client) -> None:  # noqa: F811
    a, b = make_org(), make_org()
    make_course(client, a, enroll=False)
    assert _get(client, b["trainer"])["courses"] == []
    assert _get(client, a["learner"]) == dict.fromkeys(
        ("courses", "topics", "documents", "quizzes", "attempts", "assignments", "submissions", "topic_accuracy"), []
    )
    assert client.get(f"{V1}/workspace").status_code == 401
    assert uuid.UUID(_get(client, a["trainer"])["courses"][0]["id"])
