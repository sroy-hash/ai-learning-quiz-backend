from app.ai.quiz.schemas import MCQQuestion
from app.ai.quiz.quality import validate_question_quality

from tests.ai.quiz.test_schemas import sample_mcq
from uuid import uuid4

from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.quality import validate_question_sources
from app.ai.quiz.schemas import GeneratedQuiz
from app.ai.quiz.quality import validate_question_counts

import pytest

from app.ai.quiz.quality import cosine_similarity
from app.ai.quiz.quality import detect_duplicate_questions


def test_valid_question_quality():

    question = MCQQuestion.model_validate(sample_mcq())

    errors = validate_question_quality(question)

    assert errors == []


def test_duplicate_options():

    data = sample_mcq()

    data["options"] = [
        "List", "Tuple", " TUPLE ", "Dictionary"
    ]

    question = MCQQuestion.model_validate(data)

    errors = validate_question_quality(question)

    assert "MCQ options must be distinct." in errors


def test_empty_option():

    data = sample_mcq()

    data["options"] = [
        "List", "", "Set", "Dictionary"
    ]

    question = MCQQuestion.model_validate(data)

    errors = validate_question_quality(question)

    assert "MCQ options must not be empty." in errors


def sample_chunk():

    return SourceChunk(
        chunk_id=uuid4(),
        topic_id=uuid4(),
        document_name="Python Basics.pdf",
        page_number=5,
        content="Tuples are immutable."
    )


def test_valid_source():

    chunk = sample_chunk()

    data = sample_mcq()

    data["topic_id"] = str(chunk.topic_id)
    data["source_chunk_ids"] = [str(chunk.chunk_id)]

    question = MCQQuestion.model_validate(data)

    errors = validate_question_sources(
        question,
        [chunk]
    )

    assert errors == []


def test_unknown_source_chunk():

    chunk = sample_chunk()

    data = sample_mcq()

    data["topic_id"] = str(chunk.topic_id)
    data["source_chunk_ids"] = [str(uuid4())]

    question = MCQQuestion.model_validate(data)

    errors = validate_question_sources(
        question,
        [chunk]
    )

    assert any(
        "Unknown source chunk" in error
        for error in errors
    )


def test_invalid_topic():

    chunk = sample_chunk()

    data = sample_mcq()

    data["topic_id"] = str(uuid4())
    data["source_chunk_ids"] = [str(chunk.chunk_id)]

    question = MCQQuestion.model_validate(data)

    errors = validate_question_sources(
        question,
        [chunk]
    )

    assert "Question references an invalid topic." in errors


def test_source_topic_mismatch():

    chunk1 = sample_chunk()
    chunk2 = sample_chunk()

    data = sample_mcq()

    data["topic_id"] = str(chunk1.topic_id)
    data["source_chunk_ids"] = [str(chunk2.chunk_id)]

    question = MCQQuestion.model_validate(data)

    errors = validate_question_sources(
        question,
        [chunk1, chunk2]
    )

    assert any(
        "belongs to a different topic" in error
        for error in errors
    )


def sample_fill_blank():

    return {
        "type": "fill_blank",
        "text": "The Python keyword used to define a function is ____.",
        "accepted_answers": ["def"],
        "explanation": "The def keyword defines a function.",
        "topic_id": str(uuid4()),
        "source_chunk_ids": [str(uuid4())]
    }


def test_valid_question_counts():

    quiz = GeneratedQuiz.model_validate({
        "questions": [
            sample_mcq(),
            sample_mcq(),
            sample_fill_blank()
        ]
    })

    errors = validate_question_counts(
        quiz,
        mcq_count=2,
        fill_blank_count=1
    )

    assert errors == []


def test_invalid_mcq_count():

    quiz = GeneratedQuiz.model_validate({
        "questions": [sample_mcq()]
    })

    errors = validate_question_counts(
        quiz,
        mcq_count=3,
        fill_blank_count=0
    )

    assert "Expected 3 MCQs, received 1." in errors


def test_invalid_fill_blank_count():

    quiz = GeneratedQuiz.model_validate({
        "questions": [sample_mcq()]
    })

    errors = validate_question_counts(
        quiz,
        mcq_count=1,
        fill_blank_count=2
    )

    assert (
        "Expected 2 fill-in-the-blank questions, received 0."
        in errors
    )


def test_correct_total_wrong_distribution():

    quiz = GeneratedQuiz.model_validate({
        "questions": [
            sample_mcq(),
            sample_mcq(),
            sample_mcq()
        ]
    })

    errors = validate_question_counts(
        quiz,
        mcq_count=2,
        fill_blank_count=1
    )

    assert len(errors) == 2


def test_identical_vectors():

    similarity = cosine_similarity(
        [1.0, 0.0, 0.0],
        [1.0, 0.0, 0.0]
    )

    assert similarity == pytest.approx(1.0)


def test_orthogonal_vectors():

    similarity = cosine_similarity(
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0]
    )

    assert similarity == pytest.approx(0.0)


def test_opposite_vectors():

    similarity = cosine_similarity(
        [1.0, 0.0, 0.0],
        [-1.0, 0.0, 0.0]
    )

    assert similarity == pytest.approx(-1.0)


def test_scaled_vectors():

    similarity = cosine_similarity(
        [1.0, 2.0, 3.0],
        [2.0, 4.0, 6.0]
    )

    assert similarity == pytest.approx(1.0)


def test_different_vector_dimensions():

    with pytest.raises(ValueError):

        cosine_similarity(
            [1.0, 2.0],
            [1.0, 2.0, 3.0]
        )


def test_zero_vector():

    with pytest.raises(ValueError):

        cosine_similarity(
            [0.0, 0.0, 0.0],
            [1.0, 2.0, 3.0]
        )


def test_empty_vector():

    with pytest.raises(ValueError):
        cosine_similarity([], [])


def test_non_finite_vector():

    with pytest.raises(ValueError):

        cosine_similarity(
            [float("nan"), 1.0],
            [1.0, 2.0]
        )


def test_no_duplicate_questions():

    duplicates = detect_duplicate_questions(
        new_embeddings=[
            [1.0, 0.0],
            [0.0, 1.0]
        ],
        existing_embeddings=[]
    )

    assert duplicates == {}


def test_existing_question_duplicate():

    duplicates = detect_duplicate_questions(
        new_embeddings=[[1.0, 0.0]],
        existing_embeddings=[[1.0, 0.0]]
    )

    assert 0 in duplicates

    assert (
        "existing course question"
        in duplicates[0]
    )


def test_duplicate_within_quiz():

    duplicates = detect_duplicate_questions(
        new_embeddings=[
            [1.0, 0.0],
            [1.0, 0.0]
        ],
        existing_embeddings=[]
    )

    assert 0 not in duplicates
    assert 1 in duplicates


def test_mixed_duplicate_questions():

    duplicates = detect_duplicate_questions(
        new_embeddings=[
            [1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0],
            [0.0, 1.0, 0.0],
            [0.0, 0.0, 1.0]
        ],
        existing_embeddings=[
            [1.0, 0.0, 0.0]
        ]
    )

    assert set(duplicates) == {0, 2}


def test_custom_similarity_threshold():

    duplicates = detect_duplicate_questions(
        new_embeddings=[[0.8, 0.6]],
        existing_embeddings=[[1.0, 0.0]],
        threshold=0.75
    )

    assert 0 in duplicates


def test_invalid_similarity_threshold():

    with pytest.raises(ValueError):

        detect_duplicate_questions(
            new_embeddings=[],
            existing_embeddings=[],
            threshold=1.5
        )


def test_empty_generated_questions():

    duplicates = detect_duplicate_questions(
        new_embeddings=[],
        existing_embeddings=[[1.0, 0.0]]
    )

    assert duplicates == {}