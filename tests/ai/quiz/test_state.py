from uuid import uuid4

from app.ai.quiz.state import QuizState

from tests.ai.quiz.test_quality import sample_chunk


def test_initial_state():

    state: QuizState = {
        "org_id": uuid4(),
        "course_id": uuid4(),
        "created_by": uuid4(),
        "topic_ids": [uuid4()],
        "mcq_count": 2,
        "fill_blank_count": 1,
        "difficulty": "medium",
        "repair_attempts": 0
    }

    assert state["mcq_count"] == 2
    assert state["repair_attempts"] == 0
    assert "chunks" not in state


def test_state_update():

    state: QuizState = {
        "org_id": uuid4(),
        "course_id": uuid4(),
        "created_by": uuid4(),
        "topic_ids": [uuid4()],
        "mcq_count": 2,
        "fill_blank_count": 1,
        "difficulty": "medium",
        "repair_attempts": 0
    }

    chunk = sample_chunk()

    state["chunks"] = [chunk]

    state["repair_attempts"] += 1

    assert state["chunks"] == [chunk]
    assert state["repair_attempts"] == 1