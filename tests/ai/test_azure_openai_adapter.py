"""Deterministic contract verification for AzureOpenAIAdapter across all AI schemas."""
from __future__ import annotations

import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.ai.assignments.schemas import (
    AssignmentDraft,
    AssignmentEvaluation,
    RubricDraft,
)
from app.ai.llm.adapters.azure_openai import AzureOpenAIAdapter
from app.ai.llm.schemas import ChatMessage
from app.ai.quiz.quality import QuestionSemanticVerdict
from app.ai.quiz.schemas import (
    GeneratedFillBlankQuiz,
    GeneratedMCQQuiz,
    GeneratedQuiz,
)
from app.ai.retrieval.reranker import RerankScoresOutput
from app.ai.tutor.schemas import GroundingVerdict


def _sample_payloads():
    tid, cid = str(uuid4()), str(uuid4())
    mcq = {
        "type": "mcq",
        "text": "Which keyword defines a function?",
        "options": ["def", "return", "class", "import"],
        "correct_index": 0,
        "explanation": "The def keyword defines a function.",
        "topic_id": tid,
        "source_chunk_ids": [cid],
    }
    fb = {
        "type": "fill_blank",
        "text": "The _____ keyword defines a function.",
        "accepted_answers": ["def"],
        "explanation": "def defines functions.",
        "topic_id": tid,
        "source_chunk_ids": [cid],
    }
    return [
        (GeneratedMCQQuiz, {"questions": [mcq]}),
        (GeneratedFillBlankQuiz, {"questions": [fb]}),
        (GeneratedQuiz, {"questions": [mcq, fb]}),
        (
            QuestionSemanticVerdict,
            {"supported_by_source": True, "answer_is_correct": True, "reason": "OK"},
        ),
        (GroundingVerdict, {"supported": True, "reason": "Grounded"}),
        (RerankScoresOutput, {"scores": [{"index": 0, "relevance": 0.9}]}),
        (
            AssignmentDraft,
            {
                "title": "Python Functions",
                "instructions": "Explain def.",
                "tasks": [
                    {
                        "title": "Define",
                        "prompt": "Write about def.",
                        "expected_solution_points": ["Uses def"],
                        "topic_id": tid,
                        "source_chunk_ids": [cid],
                    }
                ],
            },
        ),
        (
            RubricDraft,
            {
                "rubric": [
                    {"name": "Accuracy", "description": "Correctness", "max_points": 10}
                ]
            },
        ),
        (
            AssignmentEvaluation,
            {
                "criterion_scores": [
                    {
                        "criterion_name": "Accuracy",
                        "awarded_points": 10,
                        "max_points": 10,
                        "rationale": "Exact match.",
                    }
                ],
                "total_points": 10,
                "max_points": 10,
                "overall_feedback": "Well done.",
            },
        ),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("schema,payload", _sample_payloads())
async def test_azure_adapter_parses_every_updated_schema(schema, payload):
    captured = {}

    async def fake_create(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=json.dumps(payload)),
                    finish_reason="stop",
                )
            ],
            usage=SimpleNamespace(prompt_tokens=20, completion_tokens=15),
            model_dump=lambda: {"id": "chatcmpl-test"},
        )

    adapter = object.__new__(AzureOpenAIAdapter)
    adapter._client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=fake_create)),
        embeddings=SimpleNamespace(),
    )

    result = await adapter.chat(
        [ChatMessage(role="user", content="Generate")],
        model="gpt-4o-mini-deploy",
        response_model=schema,
    )
    assert captured["response_format"] == {"type": "json_object"}
    assert captured["model"] == "gpt-4o-mini-deploy"
    assert isinstance(result.parsed, schema)
    assert result.prompt_tokens == 20
    assert result.completion_tokens == 15


@pytest.mark.asyncio
async def test_azure_adapter_rejects_truncated_and_invalid_json():
    async def truncated_create(**kwargs):
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content='{"questions": ['),
                    finish_reason="length",
                )
            ],
            usage=None,
            model_dump=lambda: {},
        )

    adapter = object.__new__(AzureOpenAIAdapter)
    adapter._client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=truncated_create))
    )
    with pytest.raises(ValueError, match="truncated at token limit"):
        await adapter.chat(
            [ChatMessage(role="user", content="hi")],
            model="gpt-4o-mini",
            response_model=GeneratedMCQQuiz,
        )

    async def bad_json_create(**kwargs):
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="not json"),
                    finish_reason="stop",
                )
            ],
            usage=None,
            model_dump=lambda: {},
        )

    adapter._client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=bad_json_create))
    )
    with pytest.raises(ValueError, match="invalid JSON"):
        await adapter.chat(
            [ChatMessage(role="user", content="hi")],
            model="gpt-4o-mini",
            response_model=GeneratedMCQQuiz,
        )


@pytest.mark.asyncio
async def test_azure_adapter_embed_and_chat_stream():
    async def fake_embed(**kwargs):
        return SimpleNamespace(
            data=[SimpleNamespace(embedding=[0.1] * 4)],
            usage=SimpleNamespace(prompt_tokens=5),
        )

    async def fake_stream(**kwargs):
        assert kwargs["stream"] is True

        async def gen():
            for token in ("Hel", "", "lo"):
                yield SimpleNamespace(
                    choices=[SimpleNamespace(delta=SimpleNamespace(content=token))]
                )

        return gen()

    adapter = object.__new__(AzureOpenAIAdapter)
    adapter._client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=fake_stream)),
        embeddings=SimpleNamespace(create=fake_embed),
    )

    emb = await adapter.embed(["hello"], model="embed-deploy")
    assert emb.vectors == [[0.1] * 4]
    assert emb.prompt_tokens == 5

    chunks = [
        c
        async for c in adapter.chat_stream(
            [ChatMessage(role="user", content="hi")],
            model="chat-deploy",
        )
    ]
    assert chunks == ["Hel", "lo"]
