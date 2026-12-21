import re
import time
from decimal import Decimal


"""
AI Provider handoff interface.

Per the Backend Team Guide, the backend team does NOT write core AI/LLM logic —
it calls the AI team's functions through the job queue and the tutor streaming
interface. Because no external LLM SDK or API key is configured in this repo yet,
these functions provide clean, deterministic, database-grounded implementations
so every endpoint and worker job works end-to-end.

The AI team can replace the bodies of these functions (e.g., with LangGraph
workflows / OpenAI calls) without changing any router, service, or database model.
"""

DEFAULT_MODEL_NAME = "stub-local-v1"


class AIProviderError(Exception):
    """Raised when an AI provider call fails or returns unusable output."""


def _estimate_tokens(text: str) -> int:
    if not text or not text.strip():
        return 0
    return max(1, len(text.split()))


def _tokenize_keywords(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z0-9]{3,}", text.lower())
    stop_words = {
        "the", "and", "for", "with", "that", "this", "from", "what", "how",
        "why", "who", "when", "where", "are", "was", "were", "can", "will",
        "about", "into", "your", "have", "has", "does", "did",
    }
    return {word for word in words if word not in stop_words}


def rank_chunks_for_query(
    query: str,
    chunks: list[dict],
    top_k: int = 3,
) -> list[dict]:
    """Simple keyword-overlap retriever over real course document_chunks."""
    query_words = _tokenize_keywords(query)
    if not query_words or not chunks:
        return []

    scored = []
    for chunk in chunks:
        content = chunk.get("content", "")
        chunk_words = _tokenize_keywords(content)
        overlap = len(query_words.intersection(chunk_words))
        if overlap > 0:
            scored.append((overlap, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in scored[:top_k]]


def generate_tutor_answer(
    question: str,
    chunks: list[dict],
) -> dict:
    """Build a grounded tutor answer with citations from matching course chunks."""
    start = time.monotonic()
    matched = rank_chunks_for_query(question, chunks, top_k=3)

    if not matched:
        answer = (
            "I could not find matching material in this course to answer that "
            "question. Please ask about one of the uploaded course documents."
        )
        latency_ms = int((time.monotonic() - start) * 1000)
        return {
            "answer": answer,
            "grounded": False,
            "guardrail_flags": {"no_relevant_context": True},
            "citations": [],
            "model": DEFAULT_MODEL_NAME,
            "input_tokens": _estimate_tokens(question),
            "output_tokens": _estimate_tokens(answer),
            "cost_usd": Decimal("0"),
            "latency_ms": latency_ms,
        }

    citations = []
    answer_parts = ["Based on the course material:"]
    context_text = ""

    for rank, chunk in enumerate(matched, start=1):
        content = chunk["content"].strip()
        snippet = content[:200]
        context_text += " " + content
        answer_parts.append(f"{snippet} [{rank}]")
        citations.append(
            {
                "rank": rank,
                "chunk_id": chunk["id"],
                "snippet": snippet,
            }
        )

    answer = " ".join(answer_parts)
    latency_ms = int((time.monotonic() - start) * 1000)

    return {
        "answer": answer,
        "grounded": True,
        "guardrail_flags": None,
        "citations": citations,
        "model": DEFAULT_MODEL_NAME,
        "input_tokens": _estimate_tokens(question + context_text),
        "output_tokens": _estimate_tokens(answer),
        "cost_usd": Decimal("0"),
        "latency_ms": latency_ms,
    }


def generate_quiz_questions(
    mcq_count: int,
    fill_blank_count: int,
    difficulty: str,
    topic_titles: list[str],
    chunks: list[dict],
) -> dict:
    """Create draft quiz questions grounded in course topics and chunks."""
    start = time.monotonic()
    questions = []
    position = 1

    fallback_topic = topic_titles[0] if topic_titles else "Course Fundamentals"

    for i in range(mcq_count):
        topic = topic_titles[i % len(topic_titles)] if topic_titles else fallback_topic
        snippet = chunks[i % len(chunks)]["content"][:120] if chunks else f"Core concepts of {topic}."
        questions.append(
            {
                "position": position,
                "type": "mcq",
                "text": f"[Draft] Which statement best reflects {topic}?",
                "options": [
                    snippet,
                    "An unrelated networking protocol",
                    "A deprecated browser cookie format",
                    "None of the course material covers this",
                ],
                "correct_index": 0,
                "accepted_answers": None,
                "explanation": f"Derived from course material on {topic}.",
                "difficulty": difficulty,
                "points": Decimal("1"),
            }
        )
        position += 1

    for i in range(fill_blank_count):
        topic = topic_titles[i % len(topic_titles)] if topic_titles else fallback_topic
        key_word = topic.split()[0].lower()
        questions.append(
            {
                "position": position,
                "type": "fill_blank",
                "text": f"[Draft] Fill in the blank: This section introduces ____ ({topic}).",
                "options": None,
                "correct_index": None,
                "accepted_answers": [key_word, topic.lower()],
                "explanation": f"Expected key term from {topic}.",
                "difficulty": difficulty,
                "points": Decimal("1"),
            }
        )
        position += 1

    latency_ms = int((time.monotonic() - start) * 1000)
    input_tokens = sum(_estimate_tokens(c.get("content", "")) for c in chunks[:5]) + 20
    output_tokens = sum(_estimate_tokens(q["text"]) for q in questions)

    return {
        "questions": questions,
        "model": DEFAULT_MODEL_NAME,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost_usd": Decimal("0"),
        "latency_ms": latency_ms,
    }


def generate_assignment_draft(
    title: str,
    task_count: int,
    topic_titles: list[str],
) -> dict:
    """Create a draft assignment with tasks and grading criteria."""
    start = time.monotonic()
    topics_label = ", ".join(topic_titles) if topic_titles else "core course concepts"

    tasks = []
    for i in range(1, task_count + 1):
        topic = topic_titles[(i - 1) % len(topic_titles)] if topic_titles else "the course material"
        tasks.append(f"Task {i}: Explain how {topic} applies in a practical scenario.")

    criteria = [
        {
            "position": 1,
            "name": "Conceptual accuracy",
            "description": f"Accurate explanation of {topics_label}.",
            "max_marks": Decimal("10"),
        },
        {
            "position": 2,
            "name": "Practical application",
            "description": "Clear examples tied to the course material.",
            "max_marks": Decimal("10"),
        },
    ]

    instructions = f"Complete all {task_count} tasks covering {topics_label}."
    model_answer = f"[Draft] Strong answers clearly address: {'; '.join(tasks)}"
    latency_ms = int((time.monotonic() - start) * 1000)

    return {
        "title": title,
        "instructions": instructions,
        "tasks": tasks,
        "model_answer": model_answer,
        "criteria": criteria,
        "model": DEFAULT_MODEL_NAME,
        "input_tokens": _estimate_tokens(topics_label) + 20,
        "output_tokens": _estimate_tokens(instructions + " " + model_answer),
        "cost_usd": Decimal("0"),
        "latency_ms": latency_ms,
    }


def grade_submission_with_ai(
    text_answer: str,
    criteria: list[dict],
    model_answer: str | None = None,
) -> dict:
    """Produce a transparent draft AI grade per rubric criterion."""
    start = time.monotonic()
    answer_words = _tokenize_keywords(text_answer or "")
    ref_words = _tokenize_keywords(model_answer or "")

    criterion_results = []
    total_score = Decimal("0")

    for criterion in criteria:
        max_marks = Decimal(str(criterion["max_marks"]))
        # Score proportionally based on answer length + keyword overlap (placeholder logic)
        if not answer_words:
            ratio = Decimal("0")
        elif ref_words:
            overlap_ratio = len(answer_words.intersection(ref_words)) / len(ref_words)
            ratio = Decimal(str(min(1.0, max(0.4, overlap_ratio))))
        else:
            ratio = Decimal("0.7")

        ai_score = (max_marks * ratio).quantize(Decimal("0.01"))
        total_score += ai_score
        criterion_results.append(
            {
                "criterion_id": criterion["id"],
                "ai_score": ai_score,
                "ai_justification": (
                    f"Auto-graded draft score for '{criterion['name']}' "
                    f"(pending trainer review)."
                ),
            }
        )

    latency_ms = int((time.monotonic() - start) * 1000)
    return {
        "ai_grade": {
            "total": float(total_score),
            "model": DEFAULT_MODEL_NAME,
            "is_draft": True,
        },
        "criterion_scores": criterion_results,
        "model": DEFAULT_MODEL_NAME,
        "input_tokens": _estimate_tokens((text_answer or "") + " " + (model_answer or "")),
        "output_tokens": len(criterion_results) * 15,
        "cost_usd": Decimal("0"),
        "latency_ms": latency_ms,
    }


def evaluate_case_with_ai(
    question: str,
    reference_answer: str,
    reference_context: str | None,
    chunks: list[dict],
) -> dict:
    """Evaluate a single test case against course chunks and reference answer."""
    start = time.monotonic()
    tutor_out = generate_tutor_answer(question, chunks)
    answer = tutor_out["answer"]

    ref_words = _tokenize_keywords(reference_answer)
    ans_words = _tokenize_keywords(answer)
    ctx_words = _tokenize_keywords(
        (reference_context or "") + " " + " ".join(c["snippet"] for c in tutor_out["citations"])
    )

    if ref_words:
        relevancy = round(len(ref_words.intersection(ans_words)) / len(ref_words), 4)
        recall = round(len(ref_words.intersection(ctx_words)) / len(ref_words), 4)
    else:
        relevancy = 0.0
        recall = 0.0

    faithfulness = 0.85 if tutor_out["grounded"] else 0.0
    precision = 0.75 if tutor_out["citations"] else 0.0
    latency_ms = int((time.monotonic() - start) * 1000)

    return {
        "answer": answer,
        "contexts": [c["snippet"] for c in tutor_out["citations"]],
        "metrics": {
            "faithfulness": faithfulness,
            "answer_relevancy": relevancy,
            "context_precision": precision,
            "context_recall": recall,
        },
        "model": DEFAULT_MODEL_NAME,
        "input_tokens": tutor_out["input_tokens"],
        "output_tokens": tutor_out["output_tokens"],
        "cost_usd": Decimal("0"),
        "latency_ms": latency_ms,
    }
