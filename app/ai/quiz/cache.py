"""Request-scoped semantic verdict cache, embedding cache, and metrics tracker."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.quality import QuestionSemanticVerdict
from app.ai.quiz.schemas import FillBlankQuestion, MCQQuestion

VALIDATION_VERSION = "v2-short-refs-semantic"


def semantic_cache_key(
    *,
    question: MCQQuestion | FillBlankQuestion,
    cited_chunks: list[SourceChunk],
    language: str,
    judge_id: str,
    validation_version: str = VALIDATION_VERSION,
) -> str:
    """Compute a deterministic SHA-256 key covering every semantic validation input."""
    if isinstance(question, MCQQuestion):
        q_payload: dict[str, Any] = {
            "type": "mcq",
            "text": question.text.strip(),
            "options": [o.strip() for o in question.options],
            "correct_index": question.correct_index,
            "explanation": question.explanation.strip(),
        }
    else:
        q_payload = {
            "type": "fill_blank",
            "text": question.text.strip(),
            "accepted_answers": [a.strip() for a in question.accepted_answers],
            "explanation": question.explanation.strip(),
        }

    sources_payload = sorted(
        (
            {
                "chunk_id": str(c.chunk_id),
                "topic_id": str(c.topic_id),
                "content": c.content,
            }
            for c in cited_chunks
        ),
        key=lambda item: item["chunk_id"],
    )

    envelope = {
        "v": validation_version,
        "judge": judge_id,
        "language": language.strip().casefold(),
        "question": q_payload,
        "sources": sources_payload,
    }
    raw = json.dumps(envelope, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class SemanticVerdictCache:
    """Request-scoped cache of semantic judge verdicts.

    Strictly instantiated per quiz generation/regeneration request so verdicts
    can never leak across courses, users, or changed source material.
    """

    def __init__(self, *, judge_id: str = "default") -> None:
        self.judge_id = judge_id
        self._store: dict[str, QuestionSemanticVerdict] = {}
        self.hits = 0
        self.misses = 0

    def get(
        self,
        question: MCQQuestion | FillBlankQuestion,
        cited_chunks: list[SourceChunk],
        *,
        language: str,
    ) -> QuestionSemanticVerdict | None:
        key = semantic_cache_key(
            question=question,
            cited_chunks=cited_chunks,
            language=language,
            judge_id=self.judge_id,
        )
        verdict = self._store.get(key)
        if verdict is not None:
            self.hits += 1
        else:
            self.misses += 1
        return verdict

    def set(
        self,
        question: MCQQuestion | FillBlankQuestion,
        cited_chunks: list[SourceChunk],
        *,
        language: str,
        verdict: QuestionSemanticVerdict,
    ) -> None:
        key = semantic_cache_key(
            question=question,
            cited_chunks=cited_chunks,
            language=language,
            judge_id=self.judge_id,
        )
        self._store[key] = verdict


class EmbeddingCache:
    """Request-scoped embedding cache avoiding redundant embeds across repair passes."""

    def __init__(self) -> None:
        self._vectors: dict[str, list[float]] = {}
        self.hits = 0
        self.misses = 0

    async def embed_many(
        self,
        texts: list[str],
        embed_fn: Callable[[list[str]], Any],
    ) -> tuple[list[list[float]], bool]:
        """Return embeddings in input order and whether an underlying call occurred."""
        if not texts:
            return [], False

        missing_texts: list[str] = []
        seen_missing: set[str] = set()
        for text in texts:
            if text in self._vectors:
                self.hits += 1
            else:
                self.misses += 1
                if text not in seen_missing:
                    seen_missing.add(text)
                    missing_texts.append(text)

        called_provider = False
        if missing_texts:
            called_provider = True
            new_vecs = await embed_fn(missing_texts)
            if len(new_vecs) != len(missing_texts):
                raise ValueError("Embedding count does not match requested text count.")
            for text, vec in zip(missing_texts, new_vecs, strict=True):
                self._vectors[text] = vec

        return [self._vectors[t] for t in texts], called_provider


@dataclass
class QuizMetrics:
    """Request-scoped observability metrics for quiz generation and benchmarking."""

    requested_mcq: int = 0
    requested_fill_blank: int = 0
    started_at: float = field(default_factory=time.perf_counter)

    generation_calls: int = 0
    generation_failures: int = 0
    missing_question_retries: int = 0
    excess_questions_trimmed: int = 0
    source_resolution_failures: int = 0
    duplicate_failures: int = 0

    judge_calls: int = 0
    judge_cache_hits: int = 0
    judge_cache_misses: int = 0

    embedding_calls: int = 0
    embedding_cache_hits: int = 0

    repair_attempts: int = 0
    questions_repaired: int = 0

    prompt_tokens: int = 0
    completion_tokens: int = 0

    batch_durations_seconds: list[dict[str, Any]] = field(default_factory=list)
    progress_callback: Callable[[dict[str, Any]], None] | None = None

    @property
    def requested_total(self) -> int:
        return self.requested_mcq + self.requested_fill_blank

    def elapsed_seconds(self) -> float:
        return round(time.perf_counter() - self.started_at, 2)

    def emit_progress(
        self,
        *,
        phase: str,
        generated: int = 0,
        validated: int = 0,
        rejected: int = 0,
        repaired: int | None = None,
        note: str = "",
    ) -> None:
        if self.progress_callback is None:
            return
        self.progress_callback(
            {
                "phase": phase,
                "requested": self.requested_total,
                "generated": generated,
                "validated": validated,
                "rejected": rejected,
                "repaired": self.questions_repaired if repaired is None else repaired,
                "elapsed_seconds": self.elapsed_seconds(),
                "note": note,
            }
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "requested": {
                "total": self.requested_total,
                "mcq": self.requested_mcq,
                "fill_blank": self.requested_fill_blank,
            },
            "generation_calls": self.generation_calls,
            "generation_failures": self.generation_failures,
            "missing_question_retries": self.missing_question_retries,
            "excess_questions_trimmed": self.excess_questions_trimmed,
            "source_resolution_failures": self.source_resolution_failures,
            "duplicate_failures": self.duplicate_failures,
            "judge_calls": self.judge_calls,
            "judge_cache_hits": self.judge_cache_hits,
            "judge_cache_misses": self.judge_cache_misses,
            "embedding_calls": self.embedding_calls,
            "embedding_cache_hits": self.embedding_cache_hits,
            "repair_attempts": self.repair_attempts,
            "questions_repaired": self.questions_repaired,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "batch_durations_seconds": list(self.batch_durations_seconds),
            "elapsed_seconds": self.elapsed_seconds(),
        }
