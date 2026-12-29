"""The judge solves a multiple-choice question without being told which option is marked."""

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.quality import (
    LLMModuleQuizJudge,
    SolvedBlank,
    SolvedBlanks,
    SolvedChoice,
    SolvedChoices,
    _same_answer,
)
from app.ai.quiz.schemas import FillBlankQuestion, MCQQuestion

CHUNK = SourceChunk(
    chunk_id=uuid4(), topic_id=uuid4(), document_name="tools.md", page_number=1,
    content="A small torque wrench keeps every bolt at the right tension for riding.",
)


def _wrench(correct_index: int) -> MCQQuestion:
    return MCQQuestion(
        type="mcq", text="What is the primary function of a small torque wrench?",
        options=["To measure tire pressure", "To lubricate bicycle chains", "To ensure correct bolt tension", "None"],
        correct_index=correct_index, explanation="SECRET-EXPLANATION",
        topic_id=CHUNK.topic_id, source_chunk_ids=[CHUNK.chunk_id],
    )


def _model(monkeypatch, answer: str) -> list[str]:
    prompts: list[str] = []

    async def fake_chat(messages, **_):
        prompts.append(messages[-1].content)
        return SimpleNamespace(parsed=SolvedChoices(solutions=[SolvedChoice(index=1, answer=answer)]))

    monkeypatch.setattr("app.ai.llm.chat", fake_chat)
    return prompts


@pytest.mark.asyncio
async def test_a_wrong_marked_answer_is_refused_and_the_right_one_is_named(monkeypatch) -> None:
    prompts = _model(monkeypatch, "C")
    judge = LLMModuleQuizJudge(uuid4())
    wrong = await judge.judge(_wrench(1), [CHUNK])
    assert not wrong.answer_is_correct
    assert "To ensure correct bolt tension" in wrong.reason  # the writer is told what to correct
    right = await judge.judge(_wrench(2), [CHUNK])
    assert right.answer_is_correct and right.supported_by_source
    # The judge must not be influenced: same request for both, without the mark or the explanation.
    assert prompts[0] == prompts[1]
    assert "correct_index" not in prompts[0] and "SECRET-EXPLANATION" not in prompts[0]


@pytest.mark.asyncio
async def test_a_question_without_one_clear_answer_is_refused(monkeypatch) -> None:
    _model(monkeypatch, "none")
    verdict = (await LLMModuleQuizJudge(uuid4()).judge_batch([(7, _wrench(2), [CHUNK])]))[7]
    assert not verdict.supported_by_source and verdict.reason


@pytest.mark.asyncio
async def test_a_wrong_word_for_the_gap_is_refused(monkeypatch) -> None:
    prompts: list[str] = []

    async def fake_chat(messages, **_):
        prompts.append(messages[-1].content)
        return SimpleNamespace(parsed=SolvedBlanks(solutions=[SolvedBlank(index=1, answer="torque wrench")]))

    monkeypatch.setattr("app.ai.llm.chat", fake_chat)
    judge = LLMModuleQuizJudge(uuid4())

    def gap(answer: str) -> FillBlankQuestion:
        return FillBlankQuestion(
            type="fill_blank", text="A small _____ keeps every bolt at the right tension.", accepted_answers=[answer],
            explanation="SECRET-EXPLANATION", topic_id=CHUNK.topic_id, source_chunk_ids=[CHUNK.chunk_id],
        )

    assert (await judge.judge(gap("Torque wrench"), [CHUNK])).answer_is_correct
    wrong = await judge.judge(gap("brake pad"), [CHUNK])
    assert not wrong.answer_is_correct and "torque wrench" in wrong.reason
    assert prompts[0] == prompts[1] and "SECRET-EXPLANATION" not in prompts[0]


@pytest.mark.parametrize(("given", "accepted", "same"), [
    ("chains", "chain", True), ("The torque wrench", "wrench", True), ("800 tokens", "800", True),
    ("masked", "mask", True), ("800", "8000", False), ("0.85", "85", False), ("not masked", "masked", False),
    ("immutable", "mutable", False), ("chain", "handlebar", False), ("", "chain", False),
])
def test_small_differences_in_wording_are_not_a_wrong_answer(given: str, accepted: str, same: bool) -> None:
    assert _same_answer(given, accepted) is same
