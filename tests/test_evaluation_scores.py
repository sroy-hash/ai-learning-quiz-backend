"""The four quality scores, and reading a finished run from the real database."""

import pytest

from app.ai.evaluation.judge import AnswerCheck, average_scores, scores_from
from tests.b2_helpers import _run, client, make_course, make_org  # noqa: F401
from tests.test_ownership_deletion_grades_usage import _admin


def _check(**changes) -> AnswerCheck:
    base = {
        "statements": 4, "supported_statements": 3, "relevancy": 0.9, "useful_passages": [1, 3],
        "reference_facts": 2, "covered_facts": 2,
    }
    return AnswerCheck(**(base | changes))


def test_scores_follow_the_ragas_definitions():
    scores = scores_from(_check(), passages=5)
    assert scores["faithfulness"] == 0.75
    assert scores["context_recall"] == 1.0
    assert scores["context_precision"] == pytest.approx((1 / 1 + 2 / 3) / 2, abs=1e-4)


def test_impossible_counts_cannot_push_a_score_over_one():
    scores = scores_from(_check(supported_statements=9, covered_facts=7, useful_passages=[1, 1, 99]), passages=2)
    assert all(0 <= v <= 1 for v in scores.values() if v is not None)


def test_nothing_to_measure_is_not_a_zero():
    scores = scores_from(_check(statements=0, reference_facts=0), passages=0)
    assert scores["faithfulness"] is scores["context_recall"] is scores["context_precision"] is None
    assert average_scores([scores, {"faithfulness": 0.5}])["faithfulness"] == 0.5


def test_a_finished_run_can_be_read(client) -> None:  # noqa: F811
    a = make_org()
    course = make_course(client, a)
    url = f"/api/v1/courses/{course}"
    case = {"question": "Why?", "reference_answer": "Because."}
    case_id = client.post(f"{url}/eval-cases", json=case, headers=_admin()).json()["id"]
    body = {"config": {"scores": True, "max_cases": 1}}
    run_id = client.post(f"{url}/evaluations", json=body, headers=_admin()).json()["evaluation_run_id"]
    _run([("INSERT INTO evaluation_results (run_id, case_id, answer) VALUES (:r, :c, 'Because.')",
           {"r": run_id, "c": case_id})])

    run = client.get(f"/api/v1/evaluations/{run_id}", headers=_admin())
    assert run.status_code == 200, run.text
    assert run.json()["config"] == {"scores": True, "max_cases": 1}
    assert [r["case_id"] for r in run.json()["results"]] == [case_id]
