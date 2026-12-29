"""Tests for analytics (router and service). Owner: B3. Every router needs at least one test."""

from tests.b2_helpers import client, make_course, make_org, make_quiz  # noqa: E402,F401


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


def test_quiz_results(client) -> None:  # noqa: F811
    a = make_org()
    h = a["trainer"]
    course = make_course(client, a)
    client.post(f"/api/v1/courses/{course}/enrollments", json={"user_ids": [str(a["learner2_id"])]}, headers=h)
    quiz = make_quiz(course, a)
    url = f"/api/v1/quizzes/{quiz}"
    mcq = {"type": "mcq", "text": "2+2?", "options": ["1", "2", "3", "4"], "correct_index": 3}
    first = client.post(f"{url}/questions", json=mcq, headers=h).json()["id"]
    blank = {"type": "fill_blank", "text": "A ____ here", "accepted_answers": ["gap"]}
    second = client.post(f"{url}/questions", json=blank, headers=h).json()["id"]
    client.post(f"{url}/publish", headers=h)
    stats = f"/api/v1/analytics/quizzes/{quiz}"
    empty = client.get(stats, headers=h).json()
    assert (empty["submitted_attempts"], empty["median_percent"], empty["distribution"]) == (0, None, [0] * 5)

    def take(who: str, answers: list[dict], submit: bool = True) -> None:
        one = f"/api/v1/attempts/{client.post(f'{url}/attempts', headers=a[who]).json()['id']}"
        assert client.put(f"{one}/answers", json={"answers": answers}, headers=a[who]).status_code == 204
        if submit:
            assert client.post(f"{one}/submit", headers=a[who]).status_code == 200

    take("learner", [{"question_id": first, "selected_index": 1}, {"question_id": second, "text": "gap"}])
    take("learner2", [{"question_id": first, "selected_index": 3}], submit=False)
    half = client.get(stats, headers=h).json()
    assert (half["submitted_attempts"], half["open_attempts"], half["average_percent"]) == (1, 1, 50)
    assert half["distribution"] == [0, 0, 1, 0, 0]
    hardest = half["questions"][0]
    assert hardest["question_id"] == first and hardest["accuracy"] == 0
    assert hardest["most_common_wrong_answer"] == {"text": "2", "count": 1}

    learner2 = client.get("/api/v1/me/attempts", headers=a["learner2"]).json()["items"][0]["id"]
    client.post(f"/api/v1/attempts/{learner2}/submit", headers=a["learner2"])
    both = {q["question_id"]: q for q in client.get(stats, headers=h).json()["questions"]}
    # The second learner left the gap empty: that counts as not right, but not as a wrong answer.
    assert (both[second]["accuracy"], both[second]["answered"]) == (0.5, 1)
    assert both[second]["most_common_wrong_answer"] is None
    assert client.get(stats, headers=a["learner"]).status_code == 403
