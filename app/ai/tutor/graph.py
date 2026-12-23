"""LangGraph assembly for the AI tutor pipeline."""
from __future__ import annotations

from typing import Literal, Optional

from langgraph.graph import END, START, StateGraph

from app.ai.tutor.dependencies import AnswerLLM, GroundingChecker
from app.ai.tutor.nodes import (
    MAX_REGENERATION_ATTEMPTS,
    emit_events_node,
    fallback_node,
    generate_node,
    guardrail_node,
    memory_node,
    persist_node,
    retrieve_node,
    rewrite_node,
    validate_and_ground_node,
)
from app.ai.tutor.schemas import ConversationRepository, Retriever
from app.ai.tutor.state import TutorState


def _route_after_guardrail(state: TutorState) -> Literal["memory", "emit"]:
    return "emit" if state.get("refused") else "memory"


def _route_after_retrieve(state: TutorState) -> Literal["generate", "emit"]:
    return "emit" if state.get("refused") else "generate"


def _route_after_grounding(
    state: TutorState,
) -> Literal["emit", "generate", "fallback"]:
    if state.get("grounding_ok"):
        return "emit"
    flags = state.get("guardrail_flags") or []
    # Do not waste regeneration calls when the verifier itself is missing/unavailable.
    if (
        "grounding_verifier_missing" in flags
        or "grounding_verifier_unavailable" in flags
    ):
        return "fallback"
    if state.get("regeneration_attempts", 0) < MAX_REGENERATION_ATTEMPTS:
        return "generate"
    return "fallback"


def build_tutor_graph(
    *,
    llm: AnswerLLM,
    retriever: Retriever,
    grounding_checker: Optional[GroundingChecker] = None,
    require_grounding: bool = True,
    conversation_repo: Optional[ConversationRepository] = None,
    summarize_overflow: bool = False,
):
    """Compile the AI tutor LangGraph state machine."""

    async def memory(state: TutorState):
        return await memory_node(
            state,
            llm=llm,
            conversation_repo=conversation_repo,
            summarize_overflow=summarize_overflow,
        )

    async def rewrite(state: TutorState):
        return await rewrite_node(state, llm=llm)

    async def retrieve(state: TutorState):
        return await retrieve_node(state, retriever=retriever)

    async def generate(state: TutorState):
        return await generate_node(state, llm=llm)

    async def validate_and_ground(state: TutorState):
        return await validate_and_ground_node(
            state,
            grounding_checker=grounding_checker,
            require_grounding=require_grounding,
        )

    async def persist(state: TutorState):
        return await persist_node(state, conversation_repo=conversation_repo)

    graph = StateGraph(TutorState)
    graph.add_node("guardrail", guardrail_node)
    graph.add_node("memory", memory)
    graph.add_node("rewrite", rewrite)
    graph.add_node("retrieve", retrieve)
    graph.add_node("generate", generate)
    graph.add_node("validate_and_ground", validate_and_ground)
    graph.add_node("fallback", fallback_node)
    graph.add_node("emit", emit_events_node)
    graph.add_node("persist", persist)

    graph.add_edge(START, "guardrail")
    graph.add_conditional_edges(
        "guardrail",
        _route_after_guardrail,
        {"memory": "memory", "emit": "emit"},
    )
    graph.add_edge("memory", "rewrite")
    graph.add_edge("rewrite", "retrieve")
    graph.add_conditional_edges(
        "retrieve",
        _route_after_retrieve,
        {"generate": "generate", "emit": "emit"},
    )
    graph.add_edge("generate", "validate_and_ground")
    graph.add_conditional_edges(
        "validate_and_ground",
        _route_after_grounding,
        {"emit": "emit", "generate": "generate", "fallback": "fallback"},
    )
    graph.add_edge("fallback", "emit")
    graph.add_edge("emit", "persist")
    graph.add_edge("persist", END)

    return graph.compile()
