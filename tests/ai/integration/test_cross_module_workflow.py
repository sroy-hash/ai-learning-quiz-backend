"""End-to-end cross-module integration test:

Ingest ONE learning document -> retrieve through shared retrieval layer ->
  - MCQ-only quiz (GeneratedMCQQuiz)
  - Fill-in-the-blank quiz (GeneratedFillBlankQuiz)
  - Mixed quiz (split_mixed_batches=True)
  - Tutor initial question + follow-up question (HybridRetriever + adapter)
  - Assignment generation + rubric-based evaluation (TopicRetrieverAdapter)
Verify consistent source chunk IDs and document metadata across all consumers.
"""
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.ai.assignments import (
    RubricCriterion,
    evaluate_assignment_submission,
    generate_assignment,
)
from app.ai.ingestion.pipeline import ingest_document
from app.ai.ingestion.repository import (
    DocumentForIngestion,
    FakeChunkRepository,
    FakeDocumentRepository,
)
from app.ai.ingestion.types import DocumentStatus
from app.ai.quiz.pipeline import generate_quiz
from app.ai.quiz.schemas import GeneratedFillBlankQuiz, GeneratedMCQQuiz
from app.ai.retrieval import (
    HybridRetriever,
    HybridTutorRetrieverAdapter,
    LLMModuleEmbeddingAdapter,
    RetrievalSettings,
    TopicRetrieverAdapter,
)
from app.ai.tutor import ChatMessage, GroundingVerdict, run_tutor
from tests.ai.integration.repositories import (
    InMemoryChunkRepository,
    InMemoryTopicChunkRepository,
)
from tests.ai.quiz.fakes import FakeQuizRepository


@pytest.mark.asyncio
async def test_single_ingest_feeds_quiz_tutor_and_assignments(tmp_path, monkeypatch):
    org_id, course_id, topic_id, trainer_id = uuid4(), uuid4(), uuid4(), uuid4()
    document_id = str(uuid4())

    doc_path = tmp_path / "rag_basics.txt"
    doc_path.write_text(
        "Retrieval-Augmented Generation combines keyword and semantic search "
        "using Reciprocal Rank Fusion to ground language model answers."
    )

    doc_repo = FakeDocumentRepository()
    chunk_repo = FakeChunkRepository()
    doc_repo.add(
        DocumentForIngestion(
            document_id=document_id,
            org_id=str(org_id),
            course_id=str(course_id),
            file_path=str(doc_path),
        )
    )

    async def fake_embed(texts, **kwargs):
        return SimpleNamespace(vectors=[[0.8, 0.6, 0.0] for _ in texts])

    monkeypatch.setattr("app.ai.ingestion.pipeline.embed", fake_embed)

    ingest_res = await ingest_document(
        document_id,
        doc_repo=doc_repo,
        chunk_repo=chunk_repo,
        chunk_tokens=100,
        chunk_overlap=10,
    )
    assert ingest_res.status == DocumentStatus.READY

    topic_repo = InMemoryTopicChunkRepository(
        doc_repo, chunk_repo, {document_id: topic_id}
    )
    topic_retriever = TopicRetrieverAdapter(topic_repo)
    topic_chunks = await topic_retriever.get_topic_chunks(org_id, course_id, [topic_id])
    assert len(topic_chunks) == 1
    shared_chunk_id = topic_chunks[0].chunk_id

    retrieval_repo = InMemoryChunkRepository(doc_repo, chunk_repo)
    hybrid = HybridRetriever(
        retrieval_repo,
        LLMModuleEmbeddingAdapter(fake_embed, caller="tutor_retrieval"),
        settings=RetrievalSettings(
            min_rrf_score=0.0,
            min_dense_score=0.25,
            min_keyword_score=0.01,
        ),
    )
    tutor_retriever = HybridTutorRetrieverAdapter(hybrid)

    mcq_payload = {
        "type": "mcq",
        "text": "What method fuses keyword and semantic search in RAG?",
        "options": [
            "Reciprocal Rank Fusion",
            "Bubble Sort",
            "Linear Regression",
            "Hash Chaining",
        ],
        "correct_index": 0,
        "explanation": "The text specifies Reciprocal Rank Fusion.",
        "topic_id": str(topic_id),
        "source_chunk_ids": [str(shared_chunk_id)],
    }
    fb_payload = {
        "type": "fill_blank",
        "text": "RAG fuses keyword and semantic search using _____.",
        "accepted_answers": ["Reciprocal Rank Fusion"],
        "explanation": "The text names Reciprocal Rank Fusion.",
        "topic_id": str(topic_id),
        "source_chunk_ids": [str(shared_chunk_id)],
    }

    class _TypedQuizLLM:
        def __init__(self):
            self.schemas = []

        async def generate_structured(self, prompt, schema):
            self.schemas.append(schema)
            if schema is GeneratedMCQQuiz:
                return schema.model_validate({"questions": [mcq_payload]})
            if schema is GeneratedFillBlankQuiz:
                return schema.model_validate({"questions": [fb_payload]})
            raise AssertionError(f"Unexpected schema {schema}")

        async def embed(self, texts):
            # Deterministic distinct unit vectors per question text across quizzes
            basis = {
                mcq_payload["text"]: [1.0, 0.0, 0.0, 0.0],
                fb_payload["text"]: [0.0, 1.0, 0.0, 0.0],
            }
            out = []
            for text in texts:
                if text in basis:
                    out.append(basis[text])
                else:
                    raise AssertionError(f"Unexpected question text: {text!r}")
            return out

    quiz_llm = _TypedQuizLLM()
    mcq_repo = FakeQuizRepository()
    fb_repo = FakeQuizRepository()
    mixed_repo = FakeQuizRepository()

    mcq_id = await generate_quiz(
        org_id=org_id, course_id=course_id, created_by=trainer_id,
        topic_ids=[topic_id], mcq_count=1, fill_blank_count=0,
        difficulty="easy", retriever=topic_retriever, llm=quiz_llm, repository=mcq_repo,
    )
    fb_id = await generate_quiz(
        org_id=org_id, course_id=course_id, created_by=trainer_id,
        topic_ids=[topic_id], mcq_count=0, fill_blank_count=1,
        difficulty="easy", retriever=topic_retriever, llm=quiz_llm, repository=fb_repo,
    )
    mixed_id = await generate_quiz(
        org_id=org_id, course_id=course_id, created_by=trainer_id,
        topic_ids=[topic_id], mcq_count=1, fill_blank_count=1,
        difficulty="medium", retriever=topic_retriever, llm=quiz_llm,
        repository=mixed_repo, split_mixed_batches=True,
    )
    assert quiz_llm.schemas == [
        GeneratedMCQQuiz,
        GeneratedFillBlankQuiz,
        GeneratedMCQQuiz,
        GeneratedFillBlankQuiz,
    ]
    assert len(mixed_repo.quizzes[mixed_id]["quiz"].questions) == 2

    # Tutor initial question + follow-up
    async def tutor_llm(messages):
        if "Rewrite" in messages[0]["content"]:
            return "Why does RAG use Reciprocal Rank Fusion?"
        return "RAG fuses keyword and semantic search with Reciprocal Rank Fusion [1]."

    async def grounding(q, a, chunks):
        return GroundingVerdict(supported=True, reason="Grounded in chunk 1.")

    tutor_res = await run_tutor(
        org_id=str(org_id),
        course_id=str(course_id),
        question="How does RAG combine search methods?",
        retriever=tutor_retriever,
        llm=tutor_llm,
        grounding_checker=grounding,
    )
    followup_res = await run_tutor(
        org_id=str(org_id),
        course_id=str(course_id),
        question="Why does it use that?",
        history=[
            ChatMessage(role="user", content="How does RAG combine search methods?"),
            ChatMessage(role="assistant", content=tutor_res.answer),
        ],
        retriever=tutor_retriever,
        llm=tutor_llm,
        grounding_checker=grounding,
    )

    # Assignment generation + rubric evaluation
    rubric = [RubricCriterion(name="Understanding", description="Explains RRF.", max_points=10)]

    class _AssignLLM:
        async def generate_structured(self, prompt, schema, *, caller):
            if caller == "assignment_generation":
                return schema.model_validate(
                    {
                        "title": "RAG Search Fusion",
                        "instructions": "Explain how RAG combines retrieval signals.",
                        "difficulty": "medium",
                        "learning_objectives": ["Explain RRF in RAG."],
                        "tasks": [
                            {
                                "title": "Describe RRF",
                                "prompt": "Describe how keyword and semantic search combine.",
                                "expected_solution_points": ["Reciprocal Rank Fusion"],
                                "topic_id": str(topic_id),
                                "source_chunk_ids": [str(shared_chunk_id)],
                            }
                        ],
                        "rubric": [r.model_dump() for r in rubric],
                    }
                )
            return schema.model_validate(
                {
                    "criterion_scores": [
                        {
                            "criterion_name": "Understanding",
                            "awarded_points": 9,
                            "max_points": 10,
                            "rationale": "Mentions RRF clearly.",
                        }
                    ],
                    "total_points": 9,
                    "max_points": 10,
                    "overall_feedback": "Well grounded.",
                }
            )

    assignment, _ = await generate_assignment(
        org_id=org_id, course_id=course_id, created_by=trainer_id,
        topic_ids=[topic_id], task_count=1, difficulty="medium",
        learning_objectives=["Explain RRF in RAG."],
        retriever=topic_retriever, llm=_AssignLLM(), rubric=rubric,
    )
    evaluation, _ = await evaluate_assignment_submission(
        org_id=org_id, course_id=course_id, assignment_id=uuid4(),
        submission_id=uuid4(), assignment=assignment,
        submission_text="RAG combines keyword and semantic search with Reciprocal Rank Fusion.",
        llm=_AssignLLM(),
    )

    # Consistent source chunk_id and document_name across ALL consumers!
    assert str(mcq_repo.quizzes[mcq_id]["quiz"].questions[0].source_chunk_ids[0]) == str(shared_chunk_id)
    assert str(fb_repo.quizzes[fb_id]["quiz"].questions[0].source_chunk_ids[0]) == str(shared_chunk_id)
    assert tutor_res.citations[0].chunk_id == str(shared_chunk_id)
    assert followup_res.citations[0].chunk_id == str(shared_chunk_id)
    assert str(assignment.tasks[0].source_chunk_ids[0]) == str(shared_chunk_id)
    assert tutor_res.citations[0].document == topic_chunks[0].document_name == "rag_basics.txt"
    assert evaluation.total_points == 9
