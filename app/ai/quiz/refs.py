"""Request-scoped short source and topic reference mapping for quiz generation.

Replaces error-prone 36-character UUIDs inside LLM generation, repair, and
judging prompts with compact identifiers (``S1``, ``S2``, ... for source chunks
and ``T1``, ``T2``, ... for topics), then resolves them deterministically back
to canonical UUIDs before validation and persistence.
"""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, create_model

from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.schemas import (
    FillBlankQuestion,
    MCQQuestion,
)


class CompactBaseQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    text: str = Field(min_length=1)
    explanation: str = Field(min_length=1)
    topic_ref: str = Field(min_length=1)
    source_refs: list[str] = Field(min_length=1)


class CompactMCQQuestion(CompactBaseQuestion):
    type: Literal["mcq"]
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)


class CompactFillBlankQuestion(CompactBaseQuestion):
    type: Literal["fill_blank"]
    accepted_answers: list[str] = Field(min_length=1)


class CompactGeneratedQuiz(BaseModel):
    questions: list[CompactMCQQuestion | CompactFillBlankQuestion]


class CompactGeneratedMCQQuiz(BaseModel):
    questions: list[CompactMCQQuestion]


class CompactGeneratedFillBlankQuiz(BaseModel):
    questions: list[CompactFillBlankQuestion]


_EXACT_SCHEMA_CACHE: dict[tuple[str, int], type[BaseModel]] = {}


def select_compact_quiz_schema(
    mcq_count: int,
    fill_blank_count: int,
    *,
    enforce_exact_length: bool = True,
) -> type[BaseModel]:
    """Return a compact-ref quiz schema, optionally constraining exact list length."""
    if mcq_count > 0 and fill_blank_count == 0:
        if not enforce_exact_length:
            return CompactGeneratedMCQQuiz
        key = ("mcq", mcq_count)
        if key not in _EXACT_SCHEMA_CACHE:
            _EXACT_SCHEMA_CACHE[key] = create_model(
                f"CompactGeneratedMCQQuiz_{mcq_count}",
                questions=(
                    list[CompactMCQQuestion],
                    Field(min_length=mcq_count, max_length=mcq_count),
                ),
            )
        return _EXACT_SCHEMA_CACHE[key]

    if fill_blank_count > 0 and mcq_count == 0:
        if not enforce_exact_length:
            return CompactGeneratedFillBlankQuiz
        key = ("fill_blank", fill_blank_count)
        if key not in _EXACT_SCHEMA_CACHE:
            _EXACT_SCHEMA_CACHE[key] = create_model(
                f"CompactGeneratedFillBlankQuiz_{fill_blank_count}",
                questions=(
                    list[CompactFillBlankQuestion],
                    Field(min_length=fill_blank_count, max_length=fill_blank_count),
                ),
            )
        return _EXACT_SCHEMA_CACHE[key]

    total = mcq_count + fill_blank_count
    if not enforce_exact_length or total <= 0:
        return CompactGeneratedQuiz
    key = ("mixed", total)
    if key not in _EXACT_SCHEMA_CACHE:
        _EXACT_SCHEMA_CACHE[key] = create_model(
            f"CompactGeneratedQuiz_{total}",
            questions=(
                list[CompactMCQQuestion | CompactFillBlankQuestion],
                Field(min_length=total, max_length=total),
            ),
        )
    return _EXACT_SCHEMA_CACHE[key]


class SourceResolutionError(ValueError):
    """Raised when a compact or UUID source/topic reference cannot be safely resolved."""


class QuizReferenceMap:
    """Request-scoped bidirectional mapping between short refs and real UUIDs.

    Never persists globally and never fabricates or guesses unknown mappings.
    """

    def __init__(
        self,
        chunks: list[SourceChunk],
        *,
        allowed_topic_ids: list[UUID] | set[UUID] | None = None,
    ) -> None:
        self._ref_to_chunk: dict[str, SourceChunk] = {}
        self._chunk_id_to_ref: dict[UUID, str] = {}
        self._chunk_id_to_chunk: dict[UUID, SourceChunk] = {}

        self._ref_to_topic: dict[str, UUID] = {}
        self._topic_id_to_ref: dict[UUID, str] = {}

        self.allowed_topic_ids: frozenset[UUID] = (
            frozenset(allowed_topic_ids)
            if allowed_topic_ids is not None
            else frozenset(c.topic_id for c in chunks)
        )

        # Assign deterministic topic refs in order of first appearance.
        for chunk in chunks:
            if chunk.topic_id not in self._topic_id_to_ref:
                t_ref = f"T{len(self._topic_id_to_ref) + 1}"
                self._topic_id_to_ref[chunk.topic_id] = t_ref
                self._ref_to_topic[t_ref] = chunk.topic_id

            if chunk.chunk_id not in self._chunk_id_to_ref:
                s_ref = f"S{len(self._chunk_id_to_ref) + 1}"
                self._chunk_id_to_ref[chunk.chunk_id] = s_ref
                self._ref_to_chunk[s_ref] = chunk
                self._chunk_id_to_chunk[chunk.chunk_id] = chunk

    def source_ref_for(self, chunk_id: UUID) -> str:
        return self._chunk_id_to_ref[chunk_id]

    def topic_ref_for(self, topic_id: UUID) -> str:
        return self._topic_id_to_ref[topic_id]

    def resolve_topic_ref(self, raw_ref: str) -> UUID:
        token = (raw_ref or "").strip()
        upper = token.upper()
        if upper in self._ref_to_topic:
            topic_id = self._ref_to_topic[upper]
        else:
            try:
                parsed = UUID(token)
            except ValueError as exc:
                raise SourceResolutionError(f"Unknown topic reference: {raw_ref!r}") from exc
            if parsed not in self._topic_id_to_ref:
                raise SourceResolutionError(f"Unknown topic UUID: {parsed}")
            topic_id = parsed

        if topic_id not in self.allowed_topic_ids:
            raise SourceResolutionError(f"Topic {topic_id} is outside allowed course/topic scope.")
        return topic_id

    def resolve_source_ref(self, raw_ref: str) -> SourceChunk:
        token = (raw_ref or "").strip()
        upper = token.upper()
        if upper in self._ref_to_chunk:
            chunk = self._ref_to_chunk[upper]
        else:
            try:
                parsed = UUID(token)
            except ValueError as exc:
                raise SourceResolutionError(f"Unknown source reference: {raw_ref!r}") from exc
            if parsed not in self._chunk_id_to_chunk:
                raise SourceResolutionError(f"Unknown source chunk UUID: {parsed}")
            chunk = self._chunk_id_to_chunk[parsed]

        if chunk.topic_id not in self.allowed_topic_ids:
            raise SourceResolutionError(
                f"Source chunk {chunk.chunk_id} belongs to an unauthorized topic."
            )
        return chunk

    def resolve_question(
        self,
        raw: CompactMCQQuestion | CompactFillBlankQuestion,
    ) -> MCQQuestion | FillBlankQuestion:
        """Resolve a compact-ref question into a canonical UUID-backed question."""
        try:
            topic_id = self.resolve_topic_ref(raw.topic_ref)
        except SourceResolutionError:
            # Small models put a source id here. The cited sources, checked below, name the topic just as well.
            topics = {self.resolve_source_ref(s_ref).topic_id for s_ref in raw.source_refs}
            if len(topics) != 1:
                raise
            topic_id = topics.pop()
        resolved_ids: list[UUID] = []
        for s_ref in raw.source_refs:
            chunk = self.resolve_source_ref(s_ref)
            if chunk.topic_id != topic_id:
                raise SourceResolutionError(
                    f"Source reference {s_ref!r} belongs to a different topic than {raw.topic_ref!r}."
                )
            if chunk.chunk_id not in resolved_ids:
                resolved_ids.append(chunk.chunk_id)

        if not resolved_ids:
            raise SourceResolutionError("Question must cite at least one valid source reference.")

        if isinstance(raw, CompactMCQQuestion):
            return MCQQuestion(
                type="mcq",
                text=raw.text,
                options=list(raw.options),
                correct_index=raw.correct_index,
                explanation=raw.explanation,
                topic_id=topic_id,
                source_chunk_ids=resolved_ids,
            )

        return FillBlankQuestion(
            type="fill_blank",
            text=raw.text,
            accepted_answers=list(raw.accepted_answers),
            explanation=raw.explanation,
            topic_id=topic_id,
            source_chunk_ids=resolved_ids,
        )

    def encode_question(self, question: MCQQuestion | FillBlankQuestion) -> dict:
        """Serialize a canonical question using short refs for compact repair prompts."""
        topic_ref = self._topic_id_to_ref.get(question.topic_id, str(question.topic_id))
        source_refs = [
            self._chunk_id_to_ref.get(cid, str(cid))
            for cid in question.source_chunk_ids
        ]
        if isinstance(question, MCQQuestion):
            return {
                "type": "mcq",
                "text": question.text,
                "options": list(question.options),
                "correct_index": question.correct_index,
                "explanation": question.explanation,
                "topic_ref": topic_ref,
                "source_refs": source_refs,
            }
        return {
            "type": "fill_blank",
            "text": question.text,
            "accepted_answers": list(question.accepted_answers),
            "explanation": question.explanation,
            "topic_ref": topic_ref,
            "source_refs": source_refs,
        }

    def format_chunks(self, chunks: list[SourceChunk]) -> list[dict[str, str]]:
        return [
            {
                "id": self.source_ref_for(c.chunk_id),
                "topic": self.topic_ref_for(c.topic_id),
                "content": c.content,
            }
            for c in chunks
        ]
