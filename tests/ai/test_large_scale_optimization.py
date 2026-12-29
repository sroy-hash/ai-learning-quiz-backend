"""Deterministic regression tests for large-scale quiz optimization (short refs,
exact batch counts, incremental repair, verdict/embedding caching, judge resilience).
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.ai.llm.schemas import StructuredOutputError
from app.ai.quiz.cache import EmbeddingCache, QuizMetrics, SemanticVerdictCache
from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.pipeline import generate_quiz, regenerate_question
from app.ai.quiz.prompts import select_batch_chunks
from app.ai.quiz.quality import (
    LLMModuleQuizJudge,
    QuestionSemanticVerdict,
)
from app.ai.quiz.refs import (
    CompactFillBlankQuestion,
    CompactMCQQuestion,
    QuizReferenceMap,
    SourceResolutionError,
    select_compact_quiz_schema,
)
from app.ai.quiz.schemas import MCQQuestion
from tests.ai.quiz.fakes import FakeQuizRepository


def _basis_vec(index: int, dim: int = 40) -> list[float]:
    v = [0.0] * dim
    v[index % dim] = 1.0
    return v


class _DeterministicEmbedder:
    """Order- and PYTHONHASHSEED-independent, collision-free orthogonal fake embedder."""

    def __init__(self, dim: int = 128) -> None:
        self._dim = dim
        self._vectors: dict[str, list[float]] = {}

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for text in texts:
            if text not in self._vectors:
                idx = len(self._vectors)
                if idx >= self._dim:
                    raise RuntimeError(f"Exceeded deterministic basis capacity ({self._dim}).")
                self._vectors[text] = _basis_vec(idx, dim=self._dim)
            out.append(self._vectors[text])
        return out


def _make_chunks(topic_count: int = 2, per_topic: int = 2) -> tuple[list[SourceChunk], list]:
    topics = [uuid4() for _ in range(topic_count)]
    chunks = []
    for t_idx, tid in enumerate(topics):
        for c_idx in range(per_topic):
            chunks.append(
                SourceChunk(
                    chunk_id=uuid4(),
                    topic_id=tid,
                    document_name=f"doc_{t_idx}.md",
                    page_number=c_idx + 1,
                    content=f"Topic {t_idx} fact {c_idx}: distinct content about concept_{t_idx}_{c_idx}.",
                )
            )
    return chunks, topics


def _compact_mcq(i: int, topic_ref: str = "T1", source_ref: str = "S1") -> CompactMCQQuestion:
    return CompactMCQQuestion(
        type="mcq",
        text=f"Which unique mechanism handles workflow_{i} in the platform?",
        options=[f"alpha_{i}", f"beta_{i}", f"gamma_{i}", f"delta_{i}"],
        correct_index=i % 4,
        explanation=f"The correct mechanism is {['alpha', 'beta', 'gamma', 'delta'][i % 4]}_{i}.",
        topic_ref=topic_ref,
        source_refs=[source_ref],
    )


def _compact_fb(i: int, topic_ref: str = "T1", source_ref: str = "S1") -> CompactFillBlankQuestion:
    return CompactFillBlankQuestion(
        type="fill_blank",
        text=f"Component_{i} uses _____ to process task_{i}.",
        accepted_answers=[f"token_{i}"],
        explanation=f"Component_{i} relies on token_{i}.",
        topic_ref=topic_ref,
        source_refs=[source_ref],
    )


class _StaticRetriever:
    def __init__(self, chunks: list[SourceChunk]) -> None:
        self._chunks = chunks

    async def get_topic_chunks(self, course_id, topic_ids):
        allowed = set(topic_ids)
        return [c for c in self._chunks if c.topic_id in allowed]


def test_short_ref_resolution_valid_unknown_and_cross_topic() -> None:
    chunks, topics = _make_chunks(topic_count=2, per_topic=1)
    ref_map = QuizReferenceMap(chunks, allowed_topic_ids=topics)

    # Valid resolution maps S1/T1 to exact real UUIDs.
    raw = _compact_mcq(0, topic_ref="T1", source_ref="S1")
    resolved = ref_map.resolve_question(raw)
    assert isinstance(resolved, MCQQuestion)
    assert resolved.topic_id == chunks[0].topic_id
    assert resolved.source_chunk_ids == [chunks[0].chunk_id]

    # Unknown short source ref rejected.
    with pytest.raises(SourceResolutionError, match="Unknown source reference"):
        ref_map.resolve_question(_compact_mcq(0, topic_ref="T1", source_ref="S99"))
    # A source id in the place of the topic id: the cited source says which topic it is.
    assert ref_map.resolve_question(_compact_mcq(0, topic_ref="S1", source_ref="S1")).topic_id == resolved.topic_id

    # Unknown UUID rejected.
    with pytest.raises(SourceResolutionError, match="Unknown source chunk UUID"):
        ref_map.resolve_question(_compact_mcq(0, topic_ref="T1", source_ref=str(uuid4())))

    # Cross-topic mismatch rejected (T1 with S2 belonging to T2).
    with pytest.raises(SourceResolutionError, match="different topic"):
        ref_map.resolve_question(_compact_mcq(0, topic_ref="T1", source_ref="S2"))

    # Disallowed topic outside allowed_topic_ids rejected.
    restricted_map = QuizReferenceMap(chunks, allowed_topic_ids=[topics[0]])
    with pytest.raises(SourceResolutionError, match="unauthorized topic|outside allowed"):
        restricted_map.resolve_question(_compact_mcq(0, topic_ref="T2", source_ref="S2"))


def test_compact_schema_enforces_exact_length() -> None:
    mcq_schema = select_compact_quiz_schema(3, 0, enforce_exact_length=True)
    with pytest.raises(ValidationError):
        mcq_schema(questions=[_compact_mcq(0), _compact_mcq(1)])
    valid = mcq_schema(questions=[_compact_mcq(0), _compact_mcq(1), _compact_mcq(2)])
    assert len(valid.questions) == 3


def test_semantic_verdict_cache_reuse_and_invalidation() -> None:
    chunks, _ = _make_chunks(topic_count=1, per_topic=1)
    cache = SemanticVerdictCache(judge_id="TestJudge")
    verdict = QuestionSemanticVerdict(supported_by_source=True, answer_is_correct=True, reason="")
    q = MCQQuestion(
        type="mcq",
        text="What defines a function?",
        options=["def", "class", "import", "pass"],
        correct_index=0,
        explanation="The def keyword defines a function.",
        topic_id=chunks[0].topic_id,
        source_chunk_ids=[chunks[0].chunk_id],
    )

    assert cache.get(q, chunks, language="en") is None
    cache.set(q, chunks, language="en", verdict=verdict)
    assert cache.get(q, chunks, language="en") == verdict
    assert cache.hits == 1

    # Question text change invalidates cache.
    q_modified = q.model_copy(update={"correct_index": 1})
    assert cache.get(q_modified, chunks, language="en") is None

    # Source content change invalidates cache.
    changed_chunk = SourceChunk(
        chunk_id=chunks[0].chunk_id,
        topic_id=chunks[0].topic_id,
        document_name=chunks[0].document_name,
        page_number=chunks[0].page_number,
        content="Completely different source content.",
    )
    assert cache.get(q, [changed_chunk], language="en") is None

    # Language change invalidates cache.
    assert cache.get(q, chunks, language="es") is None


def test_embedding_cache_batches_only_misses() -> None:
    async def run() -> None:
        cache = EmbeddingCache()
        calls: list[list[str]] = []

        async def fake_embed(texts: list[str]) -> list[list[float]]:
            calls.append(list(texts))
            return [_basis_vec(i) for i in range(len(texts))]

        v1, called1 = await cache.embed_many(["a", "b"], fake_embed)
        assert called1 is True
        assert len(v1) == 2
        assert calls == [["a", "b"]]

        v2, called2 = await cache.embed_many(["a", "b"], fake_embed)
        assert called2 is False
        assert v2 == v1
        assert cache.hits == 2

        v3, called3 = await cache.embed_many(["a", "c"], fake_embed)
        assert called3 is True
        assert calls == [["a", "b"], ["c"]]
        assert len(v3) == 2

    asyncio.run(run())


def test_select_batch_chunks_rotates_across_topics() -> None:
    chunks, topics = _make_chunks(topic_count=3, per_topic=2)
    b0 = select_batch_chunks(chunks, batch_index=0, max_chunks=3)
    b1 = select_batch_chunks(chunks, batch_index=1, max_chunks=3)
    assert len({c.topic_id for c in b0}) == 3
    assert len({c.topic_id for c in b1}) == 3
    assert {c.chunk_id for c in b0} != {c.chunk_id for c in b1}


def test_missing_and_excessive_batch_questions_handled_deterministically() -> None:
    chunks, topics = _make_chunks(topic_count=1, per_topic=1)
    course_id = uuid4()
    repo = FakeQuizRepository()
    metrics = QuizMetrics()

    # Call 1 returns only 2 MCQs instead of 3; call 2 returns 2 (excess trimmed to 1).
    responses = [
        SimpleNamespace(questions=[_compact_mcq(0), _compact_mcq(1)]),
        SimpleNamespace(questions=[_compact_mcq(2), _compact_mcq(3)]),
    ]
    call_idx = 0

    embedder = _DeterministicEmbedder()

    class _FakeLLM:
        async def generate_structured(self, prompt: str, schema):
            nonlocal call_idx
            resp = responses[call_idx]
            call_idx += 1
            return resp

        async def embed(self, texts: list[str]) -> list[list[float]]:
            return embedder.embed_texts(texts)

    async def run() -> None:
        quiz_id = await generate_quiz(
            course_id=course_id,
            created_by=uuid4(),
            topic_ids=topics,
            mcq_count=3,
            fill_blank_count=0,
            difficulty="easy",
            retriever=_StaticRetriever(chunks),
            llm=_FakeLLM(),
            repository=repo,
            generation_batch_size=3,
            use_short_refs=True,
            metrics=metrics,
        )
        saved = repo.quizzes[quiz_id]["quiz"]
        assert len(saved.questions) == 3
        assert metrics.missing_question_retries == 1
        assert metrics.excess_questions_trimmed == 1

    asyncio.run(run())


def test_incremental_repair_preserves_accepted_and_reuses_verdict_cache() -> None:
    chunks, topics = _make_chunks(topic_count=1, per_topic=1)
    repo = FakeQuizRepository()
    metrics = QuizMetrics()
    judge_seen: list[str] = []

    q0 = _compact_mcq(0)
    q1_bad = CompactMCQQuestion(
        type="mcq",
        text="Which keyword imports modules?",
        options=["def", "return", "class", "import"],
        correct_index=2,  # Wrong; conflicts with explanation naming 'import'
        explanation="The 'import' keyword loads modules.",
        topic_ref="T1",
        source_refs=["S1"],
    )
    q1_fixed = _compact_mcq(1)

    gen_calls = 0
    embedder = _DeterministicEmbedder()

    class _FakeLLM:
        async def generate_structured(self, prompt: str, schema):
            nonlocal gen_calls
            gen_calls += 1
            if gen_calls == 1:
                return SimpleNamespace(questions=[q0, q1_bad])
            return SimpleNamespace(questions=[q1_fixed])

        async def embed(self, texts: list[str]) -> list[list[float]]:
            return embedder.embed_texts(texts)

    class _CountingJudge:
        async def judge(self, question, cited_chunks):
            judge_seen.append(question.text)
            return QuestionSemanticVerdict(supported_by_source=True, answer_is_correct=True, reason="")

    async def run() -> None:
        quiz_id = await generate_quiz(
            course_id=uuid4(),
            created_by=uuid4(),
            topic_ids=topics,
            mcq_count=2,
            fill_blank_count=0,
            difficulty="easy",
            retriever=_StaticRetriever(chunks),
            llm=_FakeLLM(),
            repository=repo,
            use_short_refs=True,
            semantic_judge=_CountingJudge(),
            metrics=metrics,
        )
        saved = repo.quizzes[quiz_id]["quiz"]
        assert len(saved.questions) == 2
        assert saved.questions[0].text == q0.text
        assert saved.questions[1].text == q1_fixed.text
        # q0 judged only ONCE (cache hit on pass 2); q1_fixed judged once after repair.
        assert judge_seen.count(q0.text) == 1
        assert judge_seen.count(q1_fixed.text) == 1
        assert metrics.judge_cache_hits >= 1
        assert metrics.questions_repaired == 1

    asyncio.run(run())


def test_judge_batch_rejects_duplicate_indices_and_falls_back_cleanly() -> None:
    chunks, _ = _make_chunks(topic_count=1, per_topic=1)
    q0 = MCQQuestion(
        type="mcq",
        text="Q0?",
        options=["a", "b", "c", "d"],
        correct_index=0,
        explanation="a",
        topic_id=chunks[0].topic_id,
        source_chunk_ids=[chunks[0].chunk_id],
    )
    q1 = q0.model_copy(update={"text": "Q1?"})
    judge = LLMModuleQuizJudge(course_id=uuid4(), batch_size=2)

    # Batch returns duplicate local index 1 and omits local index 2.
    fake_batch_result = SimpleNamespace(
        parsed={
            "verdicts": [
                {"index": 1, "supported_by_source": True, "answer_is_correct": True, "reason": ""},
                {"index": 1, "supported_by_source": False, "answer_is_correct": False, "reason": "dup"},
            ]
        }
    )

    async def run() -> None:
        with (
            patch("app.ai.llm.chat", new_callable=AsyncMock, return_value=fake_batch_result),
            patch.object(
                judge,
                "judge",
                new_callable=AsyncMock,
                return_value=QuestionSemanticVerdict(
                    supported_by_source=True, answer_is_correct=True, reason="fallback"
                ),
            ) as mock_single,
        ):
            verdicts = await judge.judge_batch([(10, q0, chunks), (11, q1, chunks)])
            assert set(verdicts.keys()) == {10, 11}
            assert mock_single.await_count == 2

    asyncio.run(run())


def test_30_question_pipeline_with_short_refs_and_metrics() -> None:
    chunks, topics = _make_chunks(topic_count=4, per_topic=3)
    repo = FakeQuizRepository()
    metrics = QuizMetrics()
    mcq_cursor = 0
    fb_cursor = 0
    embed_counter = 0
    vec_by_text: dict[str, list[float]] = {}

    class _ThirtyLLM:
        async def generate_structured(self, prompt: str, schema):
            nonlocal mcq_cursor, fb_cursor
            name = schema.__name__.lower()
            is_fb = "fillblank" in name
            # Read exact requested count from prompt reminder ("EXACTLY N question(s)")
            import re

            m = re.search(r"EXACTLY (\d+) question", prompt)
            count = int(m.group(1)) if m else 1
            if is_fb:
                qs = [
                    _compact_fb(fb_cursor + i, topic_ref="T1", source_ref="S1")
                    for i in range(count)
                ]
                fb_cursor += count
            else:
                qs = [
                    _compact_mcq(mcq_cursor + i, topic_ref="T1", source_ref="S1")
                    for i in range(count)
                ]
                mcq_cursor += count
            return SimpleNamespace(questions=qs)

        async def embed(self, texts: list[str]) -> list[list[float]]:
            nonlocal embed_counter
            out = []
            for t in texts:
                if t not in vec_by_text:
                    # Use distinct orthogonal vectors in 64-dim space so none collide.
                    v = [0.0] * 64
                    v[embed_counter % 64] = 1.0
                    embed_counter += 1
                    vec_by_text[t] = v
                out.append(vec_by_text[t])
            return out

    class _AcceptJudge:
        async def judge_batch(self, items, batch_size=3):
            return {
                idx: QuestionSemanticVerdict(supported_by_source=True, answer_is_correct=True, reason="")
                for idx, _, _ in items
            }

    async def run() -> None:
        quiz_id = await generate_quiz(
            course_id=uuid4(),
            created_by=uuid4(),
            topic_ids=topics,
            mcq_count=20,
            fill_blank_count=10,
            difficulty="medium",
            retriever=_StaticRetriever(chunks),
            llm=_ThirtyLLM(),
            repository=repo,
            split_mixed_batches=True,
            generation_batch_size=3,
            judge_batch_size=3,
            use_short_refs=True,
            max_chunks_per_batch=4,
            semantic_judge=_AcceptJudge(),
            metrics=metrics,
        )
        saved = repo.quizzes[quiz_id]["quiz"]
        assert sum(1 for q in saved.questions if q.type == "mcq") == 20
        assert sum(1 for q in saved.questions if q.type == "fill_blank") == 10
        assert metrics.generation_calls == 11  # 7 MCQ batches (3x6+2) + 4 FB batches (3x3+1)
        assert metrics.repair_attempts == 0
        assert all(q.source_chunk_ids == [chunks[0].chunk_id] for q in saved.questions)

    asyncio.run(run())


def test_exhausted_repair_never_persists_partial_quiz() -> None:
    chunks, topics = _make_chunks(topic_count=1, per_topic=1)
    repo = FakeQuizRepository()

    class _AlwaysTruncatedLLM:
        async def generate_structured(self, prompt: str, schema):
            raise StructuredOutputError("truncated", code="output_truncated")

        async def embed(self, texts: list[str]) -> list[list[float]]:
            return [_basis_vec(i) for i in range(len(texts))]

    async def run() -> None:
        with pytest.raises(ValueError, match="No question passed the checks"):
            await generate_quiz(
                course_id=uuid4(),
                created_by=uuid4(),
                topic_ids=topics,
                mcq_count=2,
                fill_blank_count=0,
                difficulty="easy",
                retriever=_StaticRetriever(chunks),
                llm=_AlwaysTruncatedLLM(),
                repository=repo,
                use_short_refs=True,
            )
        assert repo.quizzes == {}

    asyncio.run(run())


def test_regenerate_question_resolves_short_refs_and_rejects_unknown_ref() -> None:
    chunks, _ = _make_chunks(topic_count=1, per_topic=1)
    original = MCQQuestion(
        type="mcq",
        text="Old question?",
        options=["a", "b", "c", "d"],
        correct_index=0,
        explanation="a",
        topic_id=chunks[0].topic_id,
        source_chunk_ids=[chunks[0].chunk_id],
    )
    bad = _compact_mcq(0, topic_ref="T1", source_ref="S99")
    good = _compact_mcq(1, topic_ref="T1", source_ref="S1")
    responses = [SimpleNamespace(questions=[bad]), SimpleNamespace(questions=[good])]
    idx = 0

    class _FakeLLM:
        async def generate_structured(self, prompt: str, schema):
            nonlocal idx
            r = responses[idx]
            idx += 1
            return r

        async def embed(self, texts: list[str]) -> list[list[float]]:
            return [_basis_vec(i + (text == original.text)) for i, text in enumerate(texts)]

    async def run() -> None:
        replacement = await regenerate_question(
            course_id=uuid4(),
            question=original,
            chunks=chunks,
            llm=_FakeLLM(),
            use_short_refs=True,
            enable_semantic_validation=False,
            max_attempts=2,
        )
        assert isinstance(replacement, MCQQuestion)
        assert replacement.source_chunk_ids == [chunks[0].chunk_id]
        assert replacement.topic_id == chunks[0].topic_id

    asyncio.run(run())
