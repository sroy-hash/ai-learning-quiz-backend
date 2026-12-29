from typing import Any, NotRequired, TypedDict
from uuid import UUID

from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.schemas import GeneratedQuiz


class QuizState(TypedDict):

    # Trainer request
    course_id: UUID
    created_by: UUID
    topic_ids: list[UUID]
    mcq_count: int
    fill_blank_count: int
    difficulty: str
    language: NotRequired[str]

    # Retrieved learning material
    chunks: NotRequired[list[SourceChunk]]
    ref_map: NotRequired[Any]

    # Generated quiz
    generated_quiz: NotRequired[GeneratedQuiz]

    # Embeddings
    embeddings: NotRequired[list[list[float]]]
    existing_embeddings: NotRequired[list[list[float]]]
    existing_facts: NotRequired[list[str]]

    # Validation results
    accepted_indices: NotRequired[list[int]]
    rejected_questions: NotRequired[dict[int, list[str]]]
    count_errors: NotRequired[list[str]]

    # Repair tracking
    repair_attempts: int
    topped_up: NotRequired[bool]
    failed_chunks: NotRequired[set[UUID]]  # passages whose questions were rejected
    refused_questions: NotRequired[dict[int, list[Any]]]  # by question index

    # Request-scoped caches & observability (never persisted)
    verdict_cache: NotRequired[Any]
    embedding_cache: NotRequired[Any]
    metrics: NotRequired[Any]

    # Final result
    quiz_id: NotRequired[UUID]