from app.ai.quiz.prompts import (
    build_quiz_prompt,
    build_repair_prompt
)

from app.ai.quiz.schemas import (
    MCQQuestion,
    FillBlankQuestion
)

from tests.ai.quiz.test_schemas import sample_mcq

from tests.ai.quiz.test_quality import (
    sample_chunk,
    sample_fill_blank
)


def test_generation_prompt():

    chunk = sample_chunk()

    prompt = build_quiz_prompt(
        chunks=[chunk],
        mcq_count=5,
        fill_blank_count=3,
        difficulty="medium"
    )

    assert "Number of MCQs: 5" in prompt
    assert "Number of fill-in-the-blank questions: 3" in prompt
    assert "Total questions: 8" in prompt
    assert "Difficulty: medium" in prompt
    assert str(chunk.chunk_id) in prompt
    assert chunk.content in prompt


def test_repair_prompt_contains_errors():

    question = MCQQuestion.model_validate(
        sample_mcq()
    )

    prompt = build_repair_prompt(
        question=question,
        errors=["MCQ options must be distinct."],
        chunks=[sample_chunk()],
        accepted_questions=[],
        difficulty="medium"
    )

    assert "MCQ options must be distinct." in prompt
    assert question.text in prompt
    assert "Number of MCQs: 1" in prompt
    assert "Total questions: 1" in prompt


def test_repair_prompt_contains_accepted_questions():

    rejected = MCQQuestion.model_validate(
        sample_mcq()
    )

    data = sample_mcq()

    data["text"] = "Which collection stores key-value pairs?"

    accepted = MCQQuestion.model_validate(data)

    prompt = build_repair_prompt(
        question=rejected,
        errors=["Duplicate question."],
        chunks=[sample_chunk()],
        accepted_questions=[accepted],
        difficulty="medium"
    )

    assert accepted.text in prompt
    assert rejected.text in prompt


def test_fill_blank_repair_prompt():

    question = FillBlankQuestion.model_validate(
        sample_fill_blank()
    )

    prompt = build_repair_prompt(
        question=question,
        errors=["Invalid source citation."],
        chunks=[sample_chunk()],
        accepted_questions=[],
        difficulty="hard"
    )

    assert "Number of MCQs: 0" in prompt
    assert "Number of fill-in-the-blank questions: 1" in prompt
    assert "Total questions: 1" in prompt
    assert "Difficulty: hard" in prompt