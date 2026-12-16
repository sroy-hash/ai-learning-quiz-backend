from tests.b2_helpers import client, make_course, make_org, make_quiz  # noqa: F401

MCQ = {"type": "mcq", "text": "2+2?", "options": ["1", "2", "3", "4"], "correct_index": 3}


def test_edit_publish_export(client) -> None:  # noqa: F811
    a, b = make_org(), make_org()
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
    assert client.get(url, headers=b["trainer"]).status_code == 404
    assert "Two plus two?" in client.get(f"{url}/export", headers=h).text
    assert client.post(f"{url}/unpublish", headers=h).status_code == 200


def test_generate_request(client) -> None:  # noqa: F811
    a = make_org()
    cid = make_course(client, a)
    h = a["trainer"]
    tid = client.post(f"/api/v1/courses/{cid}/topics", json={"title": "T"}, headers=h).json()["id"]
    body = {"topic_ids": [tid], "question_counts": {"mcq": 3}}
    assert client.post(f"/api/v1/courses/{cid}/quizzes/generate", json=body, headers=h).status_code == 202
