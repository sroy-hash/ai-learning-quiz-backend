from tests.b2_helpers import client, make_course, make_org  # noqa: F401


def test_course_topics_and_learner_visibility(client) -> None:  # noqa: F811
    a = make_org()
    cid = make_course(client, a, enroll=False)
    assert client.get("/api/v1/courses", headers=a["learner"]).json()["total"] == 0
    assert client.get(f"/api/v1/courses/{cid}", headers=a["learner"]).status_code == 404
    assert client.post("/api/v1/courses", json={"title": "x"}, headers=a["learner"]).status_code == 403

    topic = client.post(f"/api/v1/courses/{cid}/topics", json={"title": "Loops"}, headers=a["trainer"])
    assert topic.json()["position"] == 1
    url = f"/api/v1/courses/{cid}/enrollments"
    assert len(client.post(url, json={"all_learners": True}, headers=a["trainer"]).json()) == 2
    assert client.post(url, json={"all_learners": True}, headers=a["trainer"]).json() == []
    assert client.get(f"/api/v1/courses/{cid}", headers=a["learner"]).json()["topic_count"] == 1

    # Trainer cannot enrol another trainer (must be an active learner)
    not_learner = {"user_ids": [str(a["trainer_id"])]}
    assert client.post(url, json=not_learner, headers=a["trainer"]).status_code == 422
    # Learner cannot delete a topic or course
    assert client.delete(f"/api/v1/topics/{topic.json()['id']}", headers=a["learner"]).status_code == 403
    assert client.delete(f"/api/v1/courses/{cid}", headers=a["trainer"]).status_code == 204
