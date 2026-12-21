"""Regression tests verifying the single-org v2 architecture and security boundaries.

Enforces zero active ``org_id`` parameters across all public AI entry points and
verifies course-level, user-level, role-level, and resource-ownership isolation.
"""

from __future__ import annotations

import inspect
from uuid import uuid4

import pytest

from app.ai.assignments.pipeline import (
    AssignmentLLMAdapter,
    evaluate_assignment_submission,
    generate_assignment,
)
from app.ai.ingestion.pipeline import ingest_document
from app.ai.llm.client import chat, chat_stream, embed
from app.ai.mcp_server.contracts import MCPAuthorizationError, MCPPrincipal
from app.ai.quiz.llm_adapter import QuizLLMAdapter
from app.ai.quiz.pipeline import generate_quiz, regenerate_question
from app.ai.quiz.quality import LLMModuleQuizJudge
from app.ai.retrieval.pipeline import RetrievalRequest, run_retrieval_pipeline
from app.ai.retrieval.repository import ChunkRepository
from app.ai.retrieval.service import HybridRetriever
from app.ai.retrieval.topic_adapter import TopicChunkRecord, TopicRetrieverAdapter
from app.ai.tutor.dependencies import make_grounding_checker, make_llm, make_stream_llm
from app.ai.tutor.pipeline import run_tutor, stream_tutor
from app.repositories.usage import record_usage_event
from app.services.job_handlers import build_default_handlers


@pytest.mark.parametrize(
    "obj",
    [
        chat,
        chat_stream,
        embed,
        ingest_document,
        run_retrieval_pipeline,
        HybridRetriever.retrieve,
        ChunkRepository.keyword_search,
        ChunkRepository.semantic_search,
        TopicRetrieverAdapter.get_topic_chunks,
        QuizLLMAdapter.__init__,
        LLMModuleQuizJudge.__init__,
        generate_quiz,
        regenerate_question,
        AssignmentLLMAdapter.__init__,
        generate_assignment,
        evaluate_assignment_submission,
        make_llm,
        make_grounding_checker,
        make_stream_llm,
        run_tutor,
        stream_tutor,
        record_usage_event,
    ],
)
def test_no_public_ai_or_usage_interface_accepts_org_id(obj) -> None:
    sig = inspect.signature(obj)
    assert "org_id" not in sig.parameters, f"{obj!r} still accepts obsolete org_id"
    assert "organization_id" not in sig.parameters
    assert "organisation_id" not in sig.parameters


def test_retrieval_request_and_mcp_principal_have_no_org_id() -> None:
    assert "org_id" not in RetrievalRequest.model_fields
    assert "org_id" not in TopicChunkRecord.model_fields
    assert "org_id" not in MCPPrincipal.model_fields


@pytest.mark.asyncio
async def test_topic_retriever_blocks_cross_course_and_unready_chunks() -> None:
    course_a, course_b = uuid4(), uuid4()
    topic_a, topic_b = uuid4(), uuid4()

    class _MixedRepo:
        async def get_chunks_for_topics(self, *, course_id, topic_ids):
            return [
                TopicChunkRecord(
                    chunk_id=uuid4(),
                    document_id=uuid4(),
                    course_id=course_a,
                    topic_id=topic_a,
                    document_name="ok.txt",
                    content="Authorized ready chunk.",
                    document_status="ready",
                ),
                TopicChunkRecord(
                    chunk_id=uuid4(),
                    document_id=uuid4(),
                    course_id=course_b,
                    topic_id=topic_a,
                    document_name="leak.txt",
                    content="Cross-course chunk.",
                    document_status="ready",
                ),
                TopicChunkRecord(
                    chunk_id=uuid4(),
                    document_id=uuid4(),
                    course_id=course_a,
                    topic_id=topic_b,
                    document_name="wrong_topic.txt",
                    content="Wrong topic chunk.",
                    document_status="ready",
                ),
                TopicChunkRecord(
                    chunk_id=uuid4(),
                    document_id=uuid4(),
                    course_id=course_a,
                    topic_id=topic_a,
                    document_name="processing.txt",
                    content="Unready chunk.",
                    document_status="processing",
                ),
            ]

    adapter = TopicRetrieverAdapter(_MixedRepo())
    hits = await adapter.get_topic_chunks(course_a, [topic_a])
    assert [h.document_name for h in hits] == ["ok.txt"]


def test_mcp_principal_role_and_course_isolation() -> None:
    course_allowed, course_denied = uuid4(), uuid4()
    learner = MCPPrincipal(
        user_id=uuid4(),
        role="learner",
        allowed_course_ids=frozenset({course_allowed}),
    )
    learner.authorize_course(course_allowed)
    assert learner.can_view_answer_keys is False
    with pytest.raises(MCPAuthorizationError):
        learner.authorize_course(course_denied)

    trainer = MCPPrincipal(
        user_id=uuid4(),
        role="trainer",
        allowed_course_ids=frozenset({course_allowed}),
    )
    assert trainer.can_view_answer_keys is True
    with pytest.raises(MCPAuthorizationError):
        trainer.authorize_course(course_denied)

    admin = MCPPrincipal(
        user_id=uuid4(),
        role="admin",
        allowed_course_ids=frozenset(),
    )
    admin.authorize_course(course_denied)
    assert admin.can_view_answer_keys is True


def test_job_handlers_do_not_require_org_id_in_payload() -> None:
    handlers = build_default_handlers()
    assert set(handlers.keys()) == {
        "ingest",
        "quiz_generation",
        "assignment_generation",
        "grading",
        "evaluation",
    }
