"""Questions that no repair can save are replaced by new ones; hosted models write several parts at once."""

import asyncio
from uuid import uuid4

import pytest

from app.ai.llm import parallel
from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.pipeline import generate_quiz
from app.ai.quiz.quality import hide_printed_answer, validate_fill_blank_substitution
from app.ai.quiz.schemas import FillBlankQuestion
from tests.ai.quiz.fakes import FakeQuizRepository

FACTS = [
    ("Loam holds water and still lets roots breathe.", "holds water and still lets roots breathe", "Loam"),
    ("Clay soil needs drainage before the rainy season.", "before the rainy season clay soil needs", "drainage"),
    ("Compost feeds the earthworms of a garden.", "feeds the earthworms of a garden", "Compost"),
    ("Mulch keeps sunlight away from weeds.", "keeps sunlight away from weeds", "Mulch"),
]


def _chunks():
    topic = uuid4()
    return [
        SourceChunk(chunk_id=uuid4(), topic_id=topic, document_name="garden.md", page_number=1, content=text)
        for text, _, _ in FACTS
    ]


class _Retriever:
    def __init__(self, chunks):
        self.chunks = chunks

    async def get_topic_chunks(self, course_id, topic_ids):
        return self.chunks


class _GardenLLM:
    """Writes about the first passage it is shown that ``spoiled`` does not name; about those it writes nonsense."""

    def __init__(self, chunks, spoiled=()):
        self.chunks, self.spoiled, self.running, self.most = chunks, spoiled, 0, 0

    async def generate_structured(self, prompt, schema):
        self.running += 1
        self.most = max(self.most, self.running)
        await asyncio.sleep(0.01)
        self.running -= 1
        questions = []
        for chunk, (_, rest, answer) in zip(self.chunks, FACTS, strict=True):
            if str(chunk.chunk_id) in prompt:
                gap = "" if answer in self.spoiled else "_____ "
                questions.append({
                    "type": "fill_blank", "text": f"{gap}{rest}.", "accepted_answers": [answer],
                    "explanation": f"The answer is {answer}.", "topic_id": str(chunk.topic_id),
                    "source_chunk_ids": [str(chunk.chunk_id)],
                })
        return schema.model_validate({"questions": questions[:1]})

    async def embed(self, texts):
        return [[1.0 if answer in t or rest in t else 0.0 for _, rest, answer in FACTS] + [0.1] for t in texts]


async def _generate(llm, chunks, count):
    repo = FakeQuizRepository()
    quiz_id = await generate_quiz(
        course_id=uuid4(), created_by=uuid4(), topic_ids=[chunks[0].topic_id], mcq_count=0, fill_blank_count=count,
        difficulty="easy", retriever=_Retriever(chunks), llm=llm, repository=repo,
        generation_batch_size=1, max_chunks_per_batch=1,
    )
    return [q.accepted_answers[0] for q in repo.quizzes[quiz_id]["quiz"].questions]


@pytest.mark.asyncio
async def test_a_hopeless_question_is_replaced_from_an_unused_passage(monkeypatch):
    monkeypatch.setattr(parallel.settings, "ai_parallel_calls", 1)
    chunks = _chunks()
    answers = await _generate(_GardenLLM(chunks, spoiled=("drainage",)), chunks, 3)
    assert len(answers) == 3 and "drainage" not in answers


@pytest.mark.asyncio
async def test_a_hosted_model_writes_parts_at_once_and_a_local_one_in_turn(monkeypatch):
    chunks = _chunks()
    for allowed in (1, 3):
        monkeypatch.setattr(parallel.settings, "ai_parallel_calls", allowed)
        llm = _GardenLLM(chunks)
        assert sorted(await _generate(llm, chunks, 4)) == ["Compost", "Loam", "Mulch", "drainage"]
        assert llm.most == allowed


def test_the_number_of_parallel_requests_follows_the_provider(monkeypatch):
    monkeypatch.setattr(parallel.settings, "ai_parallel_calls", None)
    monkeypatch.setattr(parallel.settings, "llm_provider", "ollama")
    assert parallel.parallel_calls() == 1
    monkeypatch.setattr(parallel.settings, "llm_provider", "openai")
    assert parallel.parallel_calls() == 4


@pytest.mark.asyncio
async def test_the_first_error_of_parallel_work_is_passed_on(monkeypatch):
    monkeypatch.setattr(parallel.settings, "ai_parallel_calls", 1)

    async def fail():
        raise ValueError("no answer")

    async def fine():
        return None

    with pytest.raises(ValueError, match="no answer"):
        await parallel.run_limited([fail(), fine(), fine()])


@pytest.mark.parametrize(
    ("text", "answer", "mended"),
    [
        ("Good _____ (drainage) keeps the roots healthy.", "drainage", "Good _____ keeps the roots healthy."),
        ("Good drainage _____ keeps the roots healthy.", "drainage", "Good _____ keeps the roots healthy."),
        ("Good Drainage keeps the roots healthy.", "drainage", "Good _____ keeps the roots healthy."),
        # Not beside the gap, or too little left to ask about: the checks decide.
        ("Drainage matters because it lets _____ escape.", "drainage", None),
        ("Good _____ (drainage).", "drainage", None),
        ("Drainage beds need drainage pipes.", "drainage", None),
    ],
)
def test_an_answer_printed_beside_its_gap_is_taken_out(text, answer, mended):
    question = FillBlankQuestion(
        type="fill_blank", text=text, accepted_answers=[answer], explanation="Water must escape.",
        topic_id=uuid4(), source_chunk_ids=[uuid4()],
    )
    result = hide_printed_answer(question)
    assert result.text == (mended or text)
    if mended:
        assert validate_fill_blank_substitution(result) == []
