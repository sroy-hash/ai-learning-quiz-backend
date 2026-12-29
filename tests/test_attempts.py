import uuid

import pytest

from app.services.marking import normalise
from tests.b2_helpers import _run, client, make_course, make_org, make_quiz  # noqa: F401

MCQ = {"type": "mcq", "text": "2+2?", "options": ["1", "2", "3", "4"], "correct_index": 3}


def published(client, a, **settings) -> tuple[str, str]:  # noqa: F811
    """A published quiz with one question: its address and the question's id."""
    url, h = f"/api/v1/quizzes/{make_quiz(make_course(client, a), a)}", a["trainer"]
    question = client.post(f"{url}/questions", json=MCQ, headers=h).json()["id"]
    assert client.put(url, json={"title": "Q", **settings}, headers=h).status_code == 200
    assert client.post(f"{url}/publish", headers=h).status_code == 200
    return url, question


def test_take_submit_and_mark(client) -> None:  # noqa: F811
    a = make_org()
    cid = make_course(client, a)
    qid = make_quiz(cid, a)
    url, h, me = f"/api/v1/quizzes/{qid}", a["trainer"], a["learner"]
    mcq = {"type": "mcq", "text": "2+2?", "options": ["1", "2", "3", "4"], "correct_index": 3, "points": 2}
    blank = {"type": "fill_blank", "text": "The capital of France is ____.", "accepted_answers": ["Paris"]}
    m = client.post(f"{url}/questions", json=mcq, headers=h).json()["id"]
    f = client.post(f"{url}/questions", json=blank, headers=h).json()["id"]
    assert client.post(f"{url}/attempts", headers=me).status_code == 404  # still a draft
    assert client.post(f"{url}/publish", headers=h).status_code == 200
    assert client.post(f"{url}/attempts", headers=a["learner2"]).status_code == 404  # not enrolled
    assert client.post(f"{url}/attempts", headers=h).status_code == 403

    started = client.post(f"{url}/attempts", headers=me)
    assert started.status_code == 201, started.text
    assert "correct_index" not in started.text and "accepted_answers" not in started.text
    assert client.post(f"{url}/attempts", headers=me).status_code == 409
    one = f"/api/v1/attempts/{started.json()['id']}"
    answers = {"answers": [{"question_id": m, "selected_index": 0}]}
    assert client.put(f"{one}/answers", json=answers, headers=me).status_code == 204
    answers = {"answers": [{"question_id": m, "selected_index": 3}, {"question_id": f, "text": "  pARis "}]}
    assert client.put(f"{one}/answers", json=answers, headers=me).status_code == 204
    open_view = client.get(one, headers=me).json()
    assert all(q["correct_index"] is None and q["accepted_answers"] is None for q in open_view["questions"])

    done = client.post(f"{one}/submit", headers=me)
    assert done.status_code == 200, done.text
    assert (done.json()["score"], done.json()["max_score"], done.json()["is_late"]) == (3, 3, False)
    assert client.post(f"{one}/submit", headers=me).status_code == 409
    assert client.put(f"{one}/answers", json=answers, headers=me).status_code == 409
    assert client.get(one, headers=a["learner2"]).status_code == 404
    assert client.get(f"{url}/attempts", headers=h).json()["total"] == 1
    assert client.get("/api/v1/me/attempts", headers=me).json()["total"] == 1


def move_deadline(attempt_id: str, seconds: int) -> None:
    sql = "UPDATE attempts SET expires_at = now() + make_interval(secs => :s) WHERE id = :i"
    _run([(sql, {"s": seconds, "i": uuid.UUID(attempt_id)})])


def test_the_server_keeps_the_time(client) -> None:  # noqa: F811
    a = make_org()
    url, question = published(client, a, time_limit_minutes=10)
    me = a["learner"]
    started = client.post(f"{url}/attempts", headers=me).json()
    assert 595 <= started["seconds_left"] <= 600
    again = client.post(f"{url}/attempts", headers=me)
    assert again.json()["error"]["details"] == [{"attempt_id": started["id"], "status": "in_progress"}]

    one = f"/api/v1/attempts/{started['id']}"
    body = {"answers": [{"question_id": question, "selected_index": 3}]}
    move_deadline(started["id"], -5)  # inside the moment of grace
    assert client.put(f"{one}/answers", json=body, headers=me).status_code == 204
    done = client.post(f"{one}/submit", headers=me).json()
    assert (done["is_late"], done["score"], done["seconds_left"]) == (False, 1, None)


def test_a_forgotten_quiz_is_handed_in_with_its_saved_answers(client) -> None:  # noqa: F811
    a = make_org()
    url, question = published(client, a, time_limit_minutes=10)
    me = a["learner"]
    attempt = client.post(f"{url}/attempts", headers=me).json()["id"]
    one = f"/api/v1/attempts/{attempt}"
    body = {"answers": [{"question_id": question, "selected_index": 3}]}
    assert client.put(f"{one}/answers", json=body, headers=me).status_code == 204
    move_deadline(attempt, -20)
    late = client.put(f"{one}/answers", json=body, headers=me)
    assert late.status_code == 409 and "time is up" in late.json()["error"]["message"]
    assert client.get(one, headers=me).json()["status"] == "in_progress"  # the browser may still hand it in
    move_deadline(attempt, -60)
    row = client.get(f"{url}/attempts", headers=a["trainer"]).json()["items"][0]
    assert (row["status"], row["score"], row["is_late"]) == ("submitted", 1, False)
    assert client.post(f"{one}/submit", headers=me).status_code == 409


def test_a_trainer_allows_a_retake(client) -> None:  # noqa: F811
    a, stranger = make_org(), make_org()
    url, _ = published(client, a)
    me = a["learner"]
    one = f"/api/v1/attempts/{client.post(f'{url}/attempts', headers=me).json()['id']}"
    client.post(f"{one}/submit", headers=me)
    assert client.delete(one, headers=me).status_code == 403
    assert client.delete(one, headers=stranger["trainer"]).status_code == 403
    assert client.delete(one, headers=a["trainer"]).status_code == 204
    assert client.get(one, headers=me).status_code == 404
    assert client.post(f"{url}/attempts", headers=me).status_code == 201


@pytest.mark.parametrize(
    ("given", "accepted", "same"),
    [
        ("  The  Mitochondria. ", "mitochondria", True),
        ("“lists”", "lists", True),
        ("key-value", "key value", True),
        ("ｐｙｔｈｏｎ", "Python", True),
        ("C++", "C", False),
        ("C#", "C", False),
        ("-2", "2", False),
        ("3.5", "35", False),
        ("the", "a", False),
        ("[]", "{}", False),
        ("!", "?", False),
    ],
)
def test_typed_answers(given: str, accepted: str, same: bool) -> None:
    assert (normalise(given) == normalise(accepted)) is same
