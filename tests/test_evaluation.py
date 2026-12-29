"""Tests for evaluation (router and service). Owner: B3. Every router needs at least one test."""

from tests.b2_helpers import client, make_course, make_org  # noqa: F401


def test_a_test_question_can_be_changed_and_deleted(client) -> None:  # noqa: F811
    a, other = make_org(), make_org()
    course = make_course(client, a)
    h, cases = a["trainer"], f"/api/v1/courses/{course}/eval-cases"
    case = client.post(cases, json={"question": "Q", "reference_answer": "A"}, headers=h).json()["id"]
    url = f"/api/v1/eval-cases/{case}"
    new = {"question": "Q2", "reference_answer": "B"}
    assert client.put(url, json=new, headers=other["trainer"]).status_code == 403
    assert client.put(url, json=new, headers=h).status_code == 200
    assert client.get(cases, headers=h).json()[0]["question"] == "Q2"
    assert client.delete(url, headers=h).status_code == 204
    assert client.get(cases, headers=h).json() == [] and client.delete(url, headers=h).status_code == 404
