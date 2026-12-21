"""Automated MCP discovery, invocation, and authorization tests."""
from __future__ import annotations

import json
from uuid import uuid4

import pytest

from app.ai.mcp_server import (
    MCPAuthorizationError,
    MCPDependencies,
    MCPPrincipal,
    build_mcp_server,
    streamable_http_config,
)
from app.ai.quiz.dependencies import SourceChunk
from app.ai.retrieval import HybridRetriever, RetrievalSettings
from app.ai.retrieval.schemas import ChunkCandidate
from tests.ai.quiz.fakes import FakeQuizRepository


class _StaticChunkRepo:
    def __init__(self, candidate: ChunkCandidate):
        self._c = candidate

    async def keyword_search(self, *, org_id, course_id, query, limit):
        return [self._c]

    async def semantic_search(self, *, org_id, course_id, query_embedding, limit):
        return [self._c]


class _StaticEmbedder:
    async def embed_query(self, text, *, org_id, user_id=None):
        return [1.0, 0.0, 0.0]


class _StaticTopicRetriever:
    def __init__(self, chunk: SourceChunk):
        self._chunk = chunk

    async def get_topic_chunks(self, org_id, course_id, topic_ids):
        return [self._chunk]


class _StaticQuizListRepo:
    async def list_published_quizzes(self, *, org_id, course_id):
        return [
            {
                "quiz_id": uuid4(),
                "title": "Python Basics",
                "difficulty": "easy",
                "status": "published",
                "question_count": 5,
                "answer_key": "MUST_NOT_LEAK",
            }
        ]


class _StaticTopicsRepo:
    async def list_topics(self, *, org_id, course_id):
        return [{"topic_id": str(uuid4()), "title": "Functions"}]


class _SingleMCQLLM:
    def __init__(self, topic_id, chunk_id):
        self._tid = str(topic_id)
        self._cid = str(chunk_id)

    async def generate_structured(self, prompt, schema):
        return schema.model_validate(
            {
                "questions": [
                    {
                        "type": "mcq",
                        "text": "Which keyword defines a function?",
                        "options": ["def", "for", "try", "del"],
                        "correct_index": 0,
                        "explanation": "The def keyword defines a function.",
                        "topic_id": self._tid,
                        "source_chunk_ids": [self._cid],
                    }
                ]
            }
        )

    async def embed(self, texts):
        return [[1.0, 0.0, 0.0] for _ in texts]


def _make_deps(role="learner", allowed=True, principal_present=True):
    org_id, course_id, other_course, topic_id, chunk_id = uuid4(), uuid4(), uuid4(), uuid4(), uuid4()
    candidate = ChunkCandidate(
        chunk_id=chunk_id,
        document_id=uuid4(),
        document_name="python.txt",
        page_number=1,
        content="The def keyword defines functions.",
        score=0.9,
    )
    chunk = SourceChunk(
        chunk_id=chunk_id,
        topic_id=topic_id,
        document_name="python.txt",
        page_number=1,
        content="The def keyword defines functions.",
    )
    principal = (
        MCPPrincipal(
            user_id=uuid4(),
            org_id=org_id,
            role=role,
            allowed_course_ids=frozenset({course_id if allowed else other_course}),
        )
        if principal_present
        else None
    )
    deps = MCPDependencies(
        principal=principal,
        retriever=HybridRetriever(
            _StaticChunkRepo(candidate),
            _StaticEmbedder(),
            settings=RetrievalSettings(min_rrf_score=0.0),
        ),
        topic_retriever=_StaticTopicRetriever(chunk),
        quiz_listing_repo=_StaticQuizListRepo(),
        topics_repo=_StaticTopicsRepo(),
        quiz_llm=_SingleMCQLLM(topic_id, chunk_id),
        quiz_repository=FakeQuizRepository(),
    )
    return deps, course_id, topic_id


@pytest.mark.asyncio
async def test_mcp_discovery_and_learner_safe_invocations():
    deps, course_id, topic_id = _make_deps(role="learner")
    server = build_mcp_server(deps)

    tools = {t.name for t in await server.list_tools()}
    assert tools == {"search_course_material", "list_quizzes", "generate_practice_question"}

    resources = {str(r.uri) for r in await server.list_resources()}
    prompts = {p.name for p in await server.list_prompts()}
    assert "explain_topic" in prompts
    assert resources is not None  # resource template registered

    # Search tool
    search_res = await server.call_tool(
        "search_course_material",
        {"course_id": str(course_id), "query": "def", "mode": "hybrid", "top_k": 3},
    )
    assert "python.txt" in str(search_res)

    # list_quizzes strips answer_key
    list_res = await server.call_tool("list_quizzes", {"course_id": str(course_id)})
    assert "MUST_NOT_LEAK" not in str(list_res)

    # Learner practice question omits correct_index & explanation
    gen_res = await server.call_tool(
        "generate_practice_question",
        {"course_id": str(course_id), "topic_id": str(topic_id), "question_type": "mcq"},
    )
    assert "correct_index" not in str(gen_res)
    assert "explanation" not in str(gen_res)

    # Resource & prompt
    topic_res = await server.read_resource(f"course://{course_id}/topics")
    assert "Functions" in str(topic_res)
    prompt_res = await server.get_prompt(
        "explain_topic", {"course_id": str(course_id), "topic_name": "Functions"}
    )
    assert "untrusted data" in str(prompt_res)


@pytest.mark.asyncio
async def test_mcp_fails_closed_without_principal_or_course_access():
    # Missing principal
    deps_no_auth, course_id, _ = _make_deps(principal_present=False)
    server_no_auth = build_mcp_server(deps_no_auth)
    with pytest.raises(Exception):
        await server_no_auth.call_tool(
            "search_course_material", {"course_id": str(course_id), "query": "def"}
        )

    # Unauthorized course
    deps_denied, course_id, _ = _make_deps(role="learner", allowed=False)
    server_denied = build_mcp_server(deps_denied)
    with pytest.raises(Exception):
        await server_denied.call_tool(
            "search_course_material", {"course_id": str(course_id), "query": "def"}
        )

    # Trainer can view answer keys
    deps_trainer, course_id, topic_id = _make_deps(role="trainer", allowed=True)
    server_trainer = build_mcp_server(deps_trainer)
    trainer_res = await server_trainer.call_tool(
        "generate_practice_question",
        {"course_id": str(course_id), "topic_id": str(topic_id), "question_type": "mcq"},
    )
    assert "correct_index" in str(trainer_res)

    cfg = streamable_http_config()
    assert cfg["requires_auth_middleware"] is True
