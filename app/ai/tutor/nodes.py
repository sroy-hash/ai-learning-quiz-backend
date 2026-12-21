"""LangGraph node implementations for the AI tutor."""
from __future__ import annotations

import logging
import re
from typing import Any, List, Optional, Tuple

from app.ai.guardrails.text import (
    detect_abusive_input,
    detect_prompt_injection,
    mask_pii,
    sanitize_user_input,
)
from app.ai.tutor.dependencies import AnswerLLM, GroundingChecker
from app.ai.tutor.memory import (
    MAX_RECENT_MESSAGES,
    split_history,
    summarize_older_messages,
)
from app.ai.tutor.prompts import NOT_FOUND_MESSAGE, build_answer_messages
from app.ai.tutor.schemas import (
    Citation,
    CitationsEvent,
    ContextChunk,
    ConversationRepository,
    DoneEvent,
    Retriever,
    TokenEvent,
    TutorEvent,
    citations_as_json,
)
from app.ai.tutor.state import TutorState

MAX_REGENERATION_ATTEMPTS = 1
logger = logging.getLogger(__name__)
_CITATION_REF_RE = re.compile(r"\[(\d+)\]")
_BLOCKED_MESSAGE = (
    "I cannot fulfill this request. Please ask a question about your course material."
)
_EMPTY_QUESTION_MESSAGE = "Please enter a question about your course material."


def extract_and_validate_citations(
    answer: str,
    chunks: List[ContextChunk],
) -> Tuple[List[Citation], List[str]]:
    """Map 1-based ``[n]`` markers in ``answer`` to ``Citation`` objects.

    Rejects any marker outside ``1..len(chunks)``.
    """
    errors: List[str] = []
    citations: List[Citation] = []
    seen_indices: set[int] = set()

    for match in _CITATION_REF_RE.findall(answer):
        idx = int(match)
        if idx < 1 or idx > len(chunks):
            errors.append(f"Invalid citation reference [{idx}].")
            continue
        if idx not in seen_indices:
            seen_indices.add(idx)
            citations.append(chunks[idx - 1].to_citation())

    return citations, errors


async def guardrail_node(state: TutorState) -> dict[str, Any]:
    flags: List[str] = []
    try:
        cleaned = sanitize_user_input(state["question"])
    except ValueError as exc:
        flags.append("input_too_long")
        return {
            "sanitized_question": "",
            "refused": True,
            "blocked_reason": str(exc),
            "guardrail_flags": flags,
            "answer": _BLOCKED_MESSAGE,
            "citations": [],
            "grounding_ok": True,
        }

    if not cleaned:
        flags.append("empty_question")
        return {
            "sanitized_question": "",
            "refused": True,
            "blocked_reason": "empty_question",
            "guardrail_flags": flags,
            "answer": _EMPTY_QUESTION_MESSAGE,
            "citations": [],
            "grounding_ok": True,
        }

    if detect_prompt_injection(cleaned):
        flags.append("prompt_injection")
        return {
            "sanitized_question": cleaned,
            "refused": True,
            "blocked_reason": "prompt_injection",
            "guardrail_flags": flags,
            "answer": _BLOCKED_MESSAGE,
            "citations": [],
            "grounding_ok": True,
        }

    if detect_abusive_input(cleaned):
        flags.append("abusive_input")
        return {
            "sanitized_question": cleaned,
            "refused": True,
            "blocked_reason": "abusive_input",
            "guardrail_flags": flags,
            "answer": _BLOCKED_MESSAGE,
            "citations": [],
            "grounding_ok": True,
        }

    masked = mask_pii(cleaned)
    if masked != cleaned:
        flags.append("pii_masked")
        cleaned = masked

    return {
        "sanitized_question": cleaned,
        "refused": False,
        "blocked_reason": None,
        "guardrail_flags": flags,
    }


async def memory_node(
    state: TutorState,
    *,
    llm: AnswerLLM,
    conversation_repo: Optional[ConversationRepository] = None,
    summarize_overflow: bool = False,
) -> dict[str, Any]:
    history = list(state.get("history") or [])
    summary = state.get("memory_summary")

    conversation_id = state.get("conversation_id")
    if conversation_repo is not None and conversation_id:
        if not history:
            history = await conversation_repo.get_history(
                org_id=state["org_id"],
                course_id=state["course_id"],
                conversation_id=conversation_id,
            )
        if summary is None:
            summary = await conversation_repo.get_summary(
                org_id=state["org_id"],
                course_id=state["course_id"],
                conversation_id=conversation_id,
            )

    older, recent = split_history(history, limit=MAX_RECENT_MESSAGES)
    if summarize_overflow and older:
        summary = await summarize_older_messages(
            older,
            llm=llm,
            existing_summary=summary,
        )

    return {
        "history": history,
        "recent_history": recent,
        "memory_summary": summary,
    }


async def rewrite_node(state: TutorState, *, llm: AnswerLLM) -> dict[str, Any]:
    question = state["sanitized_question"]
    recent = state.get("recent_history") or []
    summary = state.get("memory_summary")

    if not recent and not summary:
        return {"rewritten_query": question}

    context_lines: List[str] = []
    if summary:
        context_lines.append(f"Conversation summary: {summary}")
    for msg in recent:
        context_lines.append(f"{msg.role}: {msg.content}")

    messages = [
        {
            "role": "system",
            "content": (
                "Rewrite the learner's latest question into a standalone search "
                "query using the conversation history. Do not answer the question. "
                "Return only the rewritten query text."
            ),
        },
        {
            "role": "user",
            "content": (
                "Conversation:\n"
                + "\n".join(context_lines)
                + f"\n\nLatest question: {question}"
            ),
        },
    ]
    rewritten = (await llm(messages)).strip()
    return {"rewritten_query": rewritten or question}


async def retrieve_node(
    state: TutorState,
    *,
    retriever: Retriever,
) -> dict[str, Any]:
    query = state.get("rewritten_query") or state["sanitized_question"]
    chunks = await retriever(query, state["org_id"], state["course_id"])
    logger.info(
        "tutor_retrieve query=%r hits=%d chunk_ids=%s",
        query,
        len(chunks),
        [c.chunk_id for c in chunks],
    )
    if not chunks:
        return {
            "chunks": [],
            "answer": NOT_FOUND_MESSAGE,
            "citations": [],
            "refused": True,
            "blocked_reason": "no_relevant_context",
            "grounding_ok": True,
        }
    return {"chunks": chunks}


async def generate_node(
    state: TutorState,
    *,
    llm: AnswerLLM,
) -> dict[str, Any]:
    chunks = state.get("chunks") or []
    recent = state.get("recent_history") or []
    messages = build_answer_messages(
        state["sanitized_question"],
        chunks,
        history=recent,
    )

    summary = state.get("memory_summary")
    if summary:
        messages.insert(
            1,
            {
                "role": "system",
                "content": (
                    "Earlier conversation summary (context only, not a source "
                    f"for factual citations): {summary}"
                ),
            },
        )

    attempts = state.get("regeneration_attempts", 0)
    prior_reason = state.get("grounding_reason")
    prior_errors = state.get("citation_errors") or []
    if attempts > 0 or prior_reason or prior_errors:
        feedback_parts = []
        if prior_errors:
            feedback_parts.append("Citation errors: " + "; ".join(prior_errors))
        if prior_reason:
            feedback_parts.append("Grounding feedback: " + prior_reason)
        if feedback_parts:
            valid_refs = ", ".join(f"[{i}]" for i in range(1, len(chunks) + 1))
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "Your previous answer failed verification ("
                        + " | ".join(feedback_parts)
                        + "). Rewrite your answer using ONLY facts from "
                        "<course_material>. End EVERY factual sentence with a "
                        f"valid source number ({valid_refs}), e.g. \"... [1].\" "
                        f"Only if the sources truly do not contain the answer, "
                        f"reply with exactly: {NOT_FOUND_MESSAGE}"
                    ),
                }
            )
            attempts += 1

    answer = (await llm(messages)).strip()
    logger.info(
        "tutor_generate attempt=%d answer_preview=%r",
        attempts,
        answer[:240],
    )
    return {
        "answer": answer,
        "regeneration_attempts": attempts,
    }


async def validate_and_ground_node(
    state: TutorState,
    *,
    grounding_checker: Optional[GroundingChecker] = None,
) -> dict[str, Any]:
    answer = (state.get("answer") or "").strip()
    chunks = state.get("chunks") or []

    # Exact refusal is always valid with zero citations.
    if answer == NOT_FOUND_MESSAGE:
        return {
            "answer": NOT_FOUND_MESSAGE,
            "citations": [],
            "citation_errors": [],
            "grounding_ok": True,
            "grounding_reason": "",
        }

    citations, citation_errors = extract_and_validate_citations(answer, chunks)

    if citation_errors:
        return {
            "citations": [],
            "citation_errors": citation_errors,
            "grounding_ok": False,
            "grounding_reason": "Answer contained invalid citation references.",
        }

    if not citations:
        return {
            "citations": [],
            "citation_errors": ["Factual answer must cite at least one source [n]."],
            "grounding_ok": False,
            "grounding_reason": "Missing source citations.",
        }

    if grounding_checker is not None:
        verdict = await grounding_checker(
            state["sanitized_question"],
            answer,
            chunks,
        )
        logger.info(
            "tutor_grounding_check supported=%s reason=%r",
            verdict.supported,
            verdict.reason,
        )
        if not verdict.supported:
            return {
                "citations": [],
                "citation_errors": [],
                "grounding_ok": False,
                "grounding_reason": verdict.reason or "Claim not supported by sources.",
            }

    return {
        "citations": citations,
        "citation_errors": [],
        "grounding_ok": True,
        "grounding_reason": "",
    }


async def fallback_node(state: TutorState) -> dict[str, Any]:
    return {
        "answer": NOT_FOUND_MESSAGE,
        "citations": [],
        "refused": True,
        "blocked_reason": state.get("grounding_reason") or "grounding_failed",
    }


async def emit_events_node(state: TutorState) -> dict[str, Any]:
    answer = state.get("answer") or NOT_FOUND_MESSAGE
    citations = state.get("citations") or []
    events: List[TutorEvent] = [
        TokenEvent(text=answer),
        CitationsEvent(citations=citations),
        DoneEvent(),
    ]
    return {"events": events}


async def persist_node(
    state: TutorState,
    *,
    conversation_repo: Optional[ConversationRepository] = None,
) -> dict[str, Any]:
    conversation_id = state.get("conversation_id")
    if conversation_repo is None or not conversation_id:
        return {}

    await conversation_repo.save_turn(
        org_id=state["org_id"],
        course_id=state["course_id"],
        conversation_id=conversation_id,
        user_message=state.get("sanitized_question") or state["question"],
        assistant_message=state.get("answer") or NOT_FOUND_MESSAGE,
        citations=citations_as_json(state.get("citations") or []),
        summary=state.get("memory_summary"),
    )
    return {}
