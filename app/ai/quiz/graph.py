import logging
from typing import Literal

from langgraph.graph import END, START, StateGraph

from app.ai.errors import JobRefused
from app.ai.quiz.dependencies import LLMClient, QuizRepository, QuizRetriever
from app.ai.quiz.nodes import (
    MAX_REPAIR_ATTEMPTS,
    generate_node,
    repair_node,
    retrieve_node,
    save_node,
    top_up_node,
    validate_node,
)
from app.ai.quiz.quality import DEFAULT_JUDGE_BATCH_SIZE, QuizSemanticJudgeProtocol
from app.ai.quiz.state import QuizState

logger = logging.getLogger(__name__)


def route_after_validation(
    state: QuizState
) -> Literal["repair", "save", "top_up", "drop", "fail"]:

    has_errors = bool(
        state["rejected_questions"]
        or state["count_errors"]
    )

    if not has_errors:
        return "save"

    if state["repair_attempts"] < MAX_REPAIR_ATTEMPTS:
        return "repair"

    if not state.get("topped_up"):
        return "top_up"

    return "drop" if state["accepted_indices"] else "fail"


async def drop_node(state: QuizState):
    """Keep the good questions when some still fail after every repair (AI Team Guide, quiz step 5)."""
    kept = state["accepted_indices"]
    quiz = state["generated_quiz"]
    logger.warning(
        "quiz_questions_dropped kept=%d dropped=%s count_errors=%s",
        len(kept), state["rejected_questions"], state["count_errors"],
    )
    return {
        "generated_quiz": quiz.model_copy(update={"questions": [quiz.questions[i] for i in kept]}),
        "embeddings": [state["embeddings"][i] for i in kept],
        "accepted_indices": list(range(len(kept))),
        "rejected_questions": {},
        "count_errors": [],
    }


async def fail_node(state: QuizState):

    logger.warning(
        "quiz_failed rejected=%s count_errors=%s", state["rejected_questions"], state["count_errors"]
    )
    raise JobRefused(
        "No question passed the checks, even after several tries. Choose other topics or fewer questions, "
        "or upload material with more text."
    )


def build_quiz_graph(
    retriever: QuizRetriever,
    llm: LLMClient,
    repository: QuizRepository,
    *,
    split_mixed_batches: bool = False,
    generation_batch_size: int | None = None,
    judge_batch_size: int = DEFAULT_JUDGE_BATCH_SIZE,
    semantic_judge: QuizSemanticJudgeProtocol | None = None,
    use_short_refs: bool = False,
    max_chunks_per_batch: int | None = None,
):

    # Bind dependencies to individual nodes

    async def retrieve(state: QuizState):
        return await retrieve_node(
            state, retriever, repository
        )

    writing = {
        "split_mixed_batches": split_mixed_batches,
        "generation_batch_size": generation_batch_size,
        "use_short_refs": use_short_refs,
        "max_chunks_per_batch": max_chunks_per_batch,
    }

    async def generate(state: QuizState):
        return await generate_node(state, llm, **writing)

    async def top_up(state: QuizState):
        return await top_up_node(state, llm, **writing)

    async def validate(state: QuizState):
        return await validate_node(
            state,
            llm,
            semantic_judge=semantic_judge,
            judge_batch_size=judge_batch_size,
        )

    async def repair(state: QuizState):
        return await repair_node(
            state,
            llm,
            use_short_refs=use_short_refs,
        )

    async def save(state: QuizState):
        return await save_node(state, repository)

    # Create graph
    graph = StateGraph(QuizState)

    # Register nodes
    graph.add_node("retrieve", retrieve)
    graph.add_node("generate", generate)
    graph.add_node("validate", validate)
    graph.add_node("repair", repair)
    graph.add_node("save", save)
    graph.add_node("top_up", top_up)
    graph.add_node("drop", drop_node)
    graph.add_node("fail", fail_node)

    # Sequential connections
    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", "validate")

    # Conditional routing
    graph.add_conditional_edges(
        "validate",
        route_after_validation,
        {
            "repair": "repair",
            "save": "save",
            "top_up": "top_up",
            "drop": "drop",
            "fail": "fail"
        }
    )

    # Repair loop
    graph.add_edge("repair", "validate")
    graph.add_edge("top_up", "validate")

    # Terminal connections
    graph.add_edge("drop", "save")
    graph.add_edge("save", END)
    graph.add_edge("fail", END)

    return graph.compile()