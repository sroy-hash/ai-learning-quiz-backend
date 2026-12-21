from uuid import UUID

from app.ai.quiz.state import QuizState

from app.ai.quiz.dependencies import (
    QuizRetriever,
    LLMClient,
    QuizRepository
)
from app.ai.quiz.llm_adapter import QuizLLMAdapter
from app.ai.quiz.quality import LLMModuleQuizJudge, QuizSemanticJudgeProtocol


async def generate_quiz(
    org_id: UUID,
    course_id: UUID,
    created_by: UUID,
    topic_ids: list[UUID],
    mcq_count: int,
    fill_blank_count: int,
    difficulty: str,
    *,
    retriever: QuizRetriever,
    llm: LLMClient,
    repository: QuizRepository,
    language: str = "en",
    split_mixed_batches: bool = False,
    semantic_judge: QuizSemanticJudgeProtocol | None = None,
    enable_semantic_validation: bool = True,
) -> UUID:

    # Validate request
    if not topic_ids:
        raise ValueError(
            "At least one topic must be selected."
        )

    if mcq_count < 0 or fill_blank_count < 0:
        raise ValueError(
            "Question counts must not be negative."
        )

    if mcq_count + fill_blank_count == 0:
        raise ValueError(
            "At least one question must be requested."
        )

    if difficulty not in {"easy", "medium", "hard"}:
        raise ValueError(
            "Difficulty must be easy, medium or hard."
        )

    # Import here so request validation can be tested
    # even when LangGraph is unavailable locally
    from app.ai.quiz.graph import build_quiz_graph

    effective_judge = semantic_judge
    if (
        effective_judge is None
        and enable_semantic_validation
        and isinstance(llm, QuizLLMAdapter)
    ):
        effective_judge = LLMModuleQuizJudge(org_id)

    initial_state: QuizState = {
        "org_id": org_id,
        "course_id": course_id,
        "created_by": created_by,
        "topic_ids": topic_ids,
        "mcq_count": mcq_count,
        "fill_blank_count": fill_blank_count,
        "difficulty": difficulty,
        "language": language,
        "repair_attempts": 0
    }

    graph = build_quiz_graph(
        retriever=retriever,
        llm=llm,
        repository=repository,
        split_mixed_batches=split_mixed_batches,
        semantic_judge=effective_judge,
    )

    final_state = await graph.ainvoke(initial_state)

    return final_state["quiz_id"]