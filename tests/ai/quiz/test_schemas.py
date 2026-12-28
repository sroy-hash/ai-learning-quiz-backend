from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.ai.quiz.schemas import GeneratedQuiz


def sample_mcq():
    return {
        "type": "mcq",
        "text": "Which Python collection is immutable?",
        "options": ["List", "Tuple", "Set", "Dictionary"],
        "correct_index": 1,
        "explanation": "Tuples are immutable.",
        "topic_id": str(uuid4()),
        "source_chunk_ids": [str(uuid4())]
    }


def test_valid_mcq():
    response = {"questions": [sample_mcq()]}

    quiz = GeneratedQuiz.model_validate(response)

    assert len(quiz.questions) == 1
    assert quiz.questions[0].correct_index == 1


def test_invalid_option_count():
    question = sample_mcq()
    question["options"] = ["List", "Tuple", "Set"]

    response = {"questions": [question]}

    with pytest.raises(ValidationError):
        GeneratedQuiz.model_validate(response)


def test_invalid_correct_index():
    question = sample_mcq()
    question["correct_index"] = 5

    response = {"questions": [question]}

    with pytest.raises(ValidationError):
        GeneratedQuiz.model_validate(response)


def test_missing_source_chunks():
    question = sample_mcq()
    question["source_chunk_ids"] = []

    response = {"questions": [question]}

    with pytest.raises(ValidationError):
        GeneratedQuiz.model_validate(response)