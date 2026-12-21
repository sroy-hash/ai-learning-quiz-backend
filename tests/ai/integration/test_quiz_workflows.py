from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.ai.ingestion.pipeline import ingest_document
from app.ai.ingestion.repository import (
    DocumentForIngestion,
    FakeChunkRepository,
    FakeDocumentRepository,
)
from app.ai.quiz.pipeline import generate_quiz
from app.ai.quiz.quality import validate_question_quality
from app.ai.quiz.schemas import (
    FillBlankQuestion,
    GeneratedFillBlankQuiz,
    GeneratedMCQQuiz,
    GeneratedQuiz,
    select_quiz_schema,
)
from app.ai.retrieval import TopicRetrieverAdapter
from tests.ai.integration.repositories import InMemoryTopicChunkRepository
from tests.ai.quiz.fakes import FakeQuizRepository


class _SequenceLLM:
    def __init__(self, responses: list[dict], embeddings: list[list[float]] | None = None):
        self.responses = list(responses)
        self.embeddings = embeddings
        self.schemas_seen: list[type] = []

    async def generate_structured(self, prompt, schema):
        self.schemas_seen.append(schema)
        data = self.responses.pop(0)
        return schema.model_validate(data)

    async def embed(self, texts):
        if self.embeddings is not None:
            return self.embeddings[: len(texts)]
        # Orthogonal basis vectors so questions are not flagged as duplicates
        out = []
        for idx in range(len(texts)):
            vec = [0.0] * max(3, len(texts))
            vec[idx] = 1.0
            out.append(vec)
        return out


async def _ingest_sample(tmp_path, monkeypatch):
    org_id, course_id, topic_id, tutor_id = uuid4(), uuid4(), uuid4(), uuid4()
    doc_id = str(uuid4())
    file_path = tmp_path / "python_functions.txt"
    file_path.write_text(
        "Python uses the def keyword to define functions and return to send values back."
    )
    doc_repo = FakeDocumentRepository()
    chunk_repo = FakeChunkRepository()
    doc_repo.add(
        DocumentForIngestion(
            document_id=doc_id,
            org_id=str(org_id),
            course_id=str(course_id),
            file_path=str(file_path),
        )
    )

    async def fake_embed(texts, **kwargs):
        return SimpleNamespace(vectors=[[1.0, 0.0, 0.0] for _ in texts])

    monkeypatch.setattr("app.ai.ingestion.pipeline.embed", fake_embed)
    await ingest_document(
        doc_id,
        doc_repo=doc_repo,
        chunk_repo=chunk_repo,
        chunk_tokens=100,
        chunk_overlap=10,
    )
    topic_repo = InMemoryTopicChunkRepository(doc_repo, chunk_repo, {doc_id: topic_id})
    retriever = TopicRetrieverAdapter(topic_repo)
    chunks = await retriever.get_topic_chunks(org_id, course_id, [topic_id])
    return org_id, course_id, topic_id, tutor_id, retriever, chunks[0]


def test_select_quiz_schema():
    assert select_quiz_schema(3, 0) is GeneratedMCQQuiz
    assert select_quiz_schema(0, 3) is GeneratedFillBlankQuiz
    assert select_quiz_schema(2, 1) is GeneratedQuiz


def test_fill_blank_requires_exactly_one_blank():
    no_blank = FillBlankQuestion(
        type="fill_blank",
        text="Which keyword defines a Python function?",
        accepted_answers=["def"],
        explanation="def defines functions.",
        topic_id=uuid4(),
        source_chunk_ids=[uuid4()],
    )
    two_blanks = FillBlankQuestion(
        type="fill_blank",
        text="Python uses _____ to define _____.",
        accepted_answers=["def"],
        explanation="def defines functions.",
        topic_id=uuid4(),
        source_chunk_ids=[uuid4()],
    )
    valid = FillBlankQuestion(
        type="fill_blank",
        text="Python uses the _____ keyword to define functions.",
        accepted_answers=["def"],
        explanation="def defines functions.",
        topic_id=uuid4(),
        source_chunk_ids=[uuid4()],
    )
    assert any("exactly one blank" in e for e in validate_question_quality(no_blank))
    assert any("exactly one blank" in e for e in validate_question_quality(two_blanks))
    assert validate_question_quality(valid) == []


@pytest.mark.asyncio
async def test_fill_blank_only_and_mixed_quiz_generation(tmp_path, monkeypatch):
    org_id, course_id, topic_id, tutor_id, retriever, chunk = await _ingest_sample(
        tmp_path, monkeypatch
    )

    fb_q = {
        "type": "fill_blank",
        "text": "The _____ keyword defines a Python function.",
        "accepted_answers": ["def"],
        "explanation": "Python uses def.",
        "topic_id": str(topic_id),
        "source_chunk_ids": [str(chunk.chunk_id)],
    }
    mcq_q = {
        "type": "mcq",
        "text": "Which keyword sends a value back from a function?",
        "options": ["return", "pass", "break", "del"],
        "correct_index": 0,
        "explanation": "return sends values back.",
        "topic_id": str(topic_id),
        "source_chunk_ids": [str(chunk.chunk_id)],
    }

    # Fill-blank-only uses GeneratedFillBlankQuiz
    fb_llm = _SequenceLLM([{"questions": [fb_q]}])
    repo = FakeQuizRepository()
    fb_quiz_id = await generate_quiz(
        org_id=org_id,
        course_id=course_id,
        created_by=tutor_id,
        topic_ids=[topic_id],
        mcq_count=0,
        fill_blank_count=1,
        difficulty="easy",
        retriever=retriever,
        llm=fb_llm,
        repository=repo,
    )
    assert fb_llm.schemas_seen == [GeneratedFillBlankQuiz]
    assert repo.quizzes[fb_quiz_id]["quiz"].questions[0].type == "fill_blank"

    # Mixed uses GeneratedQuiz
    mixed_llm = _SequenceLLM([{"questions": [mcq_q, fb_q]}])
    mixed_repo = FakeQuizRepository()
    mixed_id = await generate_quiz(
        org_id=org_id,
        course_id=course_id,
        created_by=tutor_id,
        topic_ids=[topic_id],
        mcq_count=1,
        fill_blank_count=1,
        difficulty="medium",
        retriever=retriever,
        llm=mixed_llm,
        repository=mixed_repo,
    )
    assert mixed_llm.schemas_seen == [GeneratedQuiz]
    assert len(mixed_repo.quizzes[mixed_id]["quiz"].questions) == 2


@pytest.mark.asyncio
async def test_repair_uses_typed_schema_and_never_saves_invalid_output(tmp_path, monkeypatch):
    org_id, course_id, topic_id, tutor_id, retriever, chunk = await _ingest_sample(
        tmp_path, monkeypatch
    )

    bad_fb = {
        "type": "fill_blank",
        "text": "Missing a blank entirely.",
        "accepted_answers": ["def"],
        "explanation": "def defines functions.",
        "topic_id": str(topic_id),
        "source_chunk_ids": [str(chunk.chunk_id)],
    }
    good_fb = {
        "type": "fill_blank",
        "text": "The _____ keyword defines a Python function.",
        "accepted_answers": ["def"],
        "explanation": "def defines functions.",
        "topic_id": str(topic_id),
        "source_chunk_ids": [str(chunk.chunk_id)],
    }

    # Initial fails (no blank), repair uses GeneratedFillBlankQuiz and succeeds
    llm = _SequenceLLM([{"questions": [bad_fb]}, {"questions": [good_fb]}])
    repo = FakeQuizRepository()
    quiz_id = await generate_quiz(
        org_id=org_id,
        course_id=course_id,
        created_by=tutor_id,
        topic_ids=[topic_id],
        mcq_count=0,
        fill_blank_count=1,
        difficulty="easy",
        retriever=retriever,
        llm=llm,
        repository=repo,
    )
    assert llm.schemas_seen == [GeneratedFillBlankQuiz, GeneratedFillBlankQuiz]
    assert quiz_id in repo.quizzes

    # Exhausted repair attempts never save invalid output
    bad_source = {**good_fb, "source_chunk_ids": [str(uuid4())]}
    failing_llm = _SequenceLLM(
        [{"questions": [bad_source]}, {"questions": [bad_source]}, {"questions": [bad_source]}]
    )
    failing_repo = FakeQuizRepository()
    with pytest.raises(ValueError, match="maximum repair attempts"):
        await generate_quiz(
            org_id=org_id,
            course_id=course_id,
            created_by=tutor_id,
            topic_ids=[topic_id],
            mcq_count=0,
            fill_blank_count=1,
            difficulty="easy",
            retriever=retriever,
            llm=failing_llm,
            repository=failing_repo,
        )
    assert failing_repo.quizzes == {}
