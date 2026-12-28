"""Tests for analytics (router and service). Owner: B3. Every router needs at least one test."""

from tests.b2_helpers import _run, client, make_course, make_org, make_quiz  # noqa: E402,F401


def test_quiz_analytics_and_weak_topics_use_real_answers(client) -> None:  # noqa: F811
    a = make_org()
    cid = make_course(client, a)
    topic = client.post(f"/api/v1/courses/{cid}/topics", json={"title": "Maths"}, headers=a["trainer"]).json()["id"]
    quiz = f"/api/v1/quizzes/{make_quiz(cid, a)}"
    ids = []
    for text in ("2+2?", "3+3?"):
        body = {
            "type": "mcq", "text": text, "topic_id": topic, "options": ["1", "2", "3", "4"], "correct_index": 3,
        }
        ids.append(client.post(f"{quiz}/questions", json=body, headers=a["trainer"]).json()["id"])
    assert client.post(f"{quiz}/publish", headers=a["trainer"]).status_code == 200
    attempt = f"/api/v1/attempts/{client.post(f'{quiz}/attempts', headers=a['learner']).json()['id']}"
    answers = [{"question_id": ids[0], "selected_index": 0}, {"question_id": ids[1], "selected_index": 3}]
    client.put(f"{attempt}/answers", json={"answers": answers}, headers=a["learner"])
    assert client.post(f"{attempt}/submit", headers=a["learner"]).status_code == 200

    stats_url = quiz.replace("/quizzes/", "/analytics/quizzes/")
    weak_url = f"/api/v1/analytics/courses/{cid}/weak-topics"
    stats = client.get(stats_url, headers=a["trainer"])
    assert stats.status_code == 200, stats.text
    assert stats.json()["submitted_attempts"] == 1
    assert [(q["question_id"], q["accuracy"]) for q in stats.json()["questions"]] == [(ids[0], 0.0), (ids[1], 1.0)]
    weak = client.get(weak_url, headers=a["trainer"])
    assert weak.status_code == 200, weak.text
    assert [(t["topic_id"], t["attempts"], t["accuracy"]) for t in weak.json()] == [(topic, 2, 0.5)]

    other = make_org()["trainer"]
    assert client.get(stats_url, headers=other).status_code == 403
    assert client.get(weak_url, headers=other).status_code == 403

    # ON DELETE rules block removing a course while its questions reference a topic, so clear the quiz first.
    params = {"c": cid}
    _run(
        [
            ("DELETE FROM attempts WHERE quiz_id IN (SELECT id FROM quizzes WHERE course_id = :c)", params),
            ("DELETE FROM quizzes WHERE course_id = :c", params),
        ]
    )
