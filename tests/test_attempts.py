from tests.b2_helpers import client, make_course, make_org, make_quiz  # noqa: F401


def test_take_submit_and_mark(client) -> None:  # noqa: F811
    a, b = make_org(), make_org()
    cid = make_course(client, a)
    qid = make_quiz(cid, a)
    url, h, me = f"/api/v1/quizzes/{qid}", a["trainer"], a["learner"]
    mcq = {"type": "mcq", "text": "2+2?", "options": ["1", "2", "3", "4"], "correct_index": 3, "points": 2}
    blank = {"type": "fill_blank", "text": "Capital of France?", "accepted_answers": ["Paris"]}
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
    assert client.post(f"{url}/unpublish", headers=h).status_code == 409
    assert client.get(one, headers=a["learner2"]).status_code == 404
    assert client.get(one, headers=b["trainer"]).status_code == 404
    assert client.get(f"{url}/attempts", headers=h).json()["total"] == 1
    assert client.get("/api/v1/me/attempts", headers=me).json()["total"] == 1
