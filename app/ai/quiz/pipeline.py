from uuid import UUID

from app.ai.quiz.state import QuizState

from app.ai.quiz.dependencies import (
    QuizRetriever,
    LLMClient,
    QuizRepository
)
from app.ai.quiz.llm_adapter import QuizLLMAdapter
from app.ai.quiz.quality import (
    DEFAULT_JUDGE_BATCH_SIZE,
    LLMModuleQuizJudge,
    QuizSemanticJudgeProtocol,
)


async def generate_quiz(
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
    generation_batch_size: int | None = None,
    judge_batch_size: int = DEFAULT_JUDGE_BATCH_SIZE,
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

    if judge_batch_size < 1:
        raise ValueError("judge_batch_size must be at least 1.")

    effective_judge = semantic_judge
    if (
        effective_judge is None
        and enable_semantic_validation
        and isinstance(llm, QuizLLMAdapter)
    ):
        effective_judge = LLMModuleQuizJudge(course_id, batch_size=judge_batch_size)

    initial_state: QuizState = {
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
        generation_batch_size=generation_batch_size,
        judge_batch_size=judge_batch_size,
        semantic_judge=effective_judge,
    )

    final_state = await graph.ainvoke(initial_state)

    return final_state["quiz_id"]


async def regenerate_question(
    *,
    course_id: UUID,
    question,
    chunks,
    accepted_questions=None,
    existing_embeddings: list[list[float]] | None = None,
    difficulty: str = "medium",
    hint: str | None = None,
    language: str = "en",
    llm: LLMClient,
    semantic_judge: QuizSemanticJudgeProtocol | None = None,
    enable_semantic_validation: bool = True,
    max_attempts: int = 2,
    duplicate_threshold: float = 0.90,
    judge_batch_size: int = DEFAULT_JUDGE_BATCH_SIZE,
):
    """Regenerate a single quiz question while leaving the rest of the quiz unchanged.

    Matches the AI Team Guide interface table entry ``Regenerate question``.
    Enforces exact question type preservation, quality/source/language checks,
    explanation/answer consistency, semantic duplicate detection against both
    accepted quiz questions and existing course embeddings, source-specific
    semantic judging, and bounded retries.
    """
    from pydantic import ValidationError

    from app.ai.llm.schemas import StructuredOutputError
    from app.ai.quiz.prompts import build_repair_prompt
    from app.ai.quiz.quality import (
        detect_duplicate_questions,
        validate_language_script,
        validate_question_quality,
        validate_question_sources,
    )
    from app.ai.quiz.schemas import (
        MCQQuestion,
        select_quiz_schema,
    )

    if difficulty not in {"easy", "medium", "hard"}:
        raise ValueError("Difficulty must be easy, medium or hard.")
    if not chunks:
        raise ValueError("At least one source chunk is required.")

    if judge_batch_size < 1:
        raise ValueError("judge_batch_size must be at least 1.")

    effective_judge = semantic_judge
    if (
        effective_judge is None
        and enable_semantic_validation
        and isinstance(llm, QuizLLMAdapter)
    ):
        effective_judge = LLMModuleQuizJudge(course_id, batch_size=judge_batch_size)

    is_mcq = isinstance(question, MCQQuestion)
    schema = select_quiz_schema(1 if is_mcq else 0, 0 if is_mcq else 1)
    chunk_map = {c.chunk_id: c for c in chunks}
    source_text = "\n".join(c.content for c in chunks)
    accepted = list(accepted_questions or [])

    # Pre-embed accepted quiz questions + combine with existing course embeddings.
    comparison_embeddings: list[list[float]] = list(existing_embeddings or [])
    if accepted:
        accepted_vecs = await llm.embed([q.text for q in accepted])
        if len(accepted_vecs) != len(accepted):
            raise ValueError("Embedding count does not match accepted question count.")
        comparison_embeddings.extend(accepted_vecs)

    errors: list[str] = [f"Trainer hint: {hint.strip()}"] if hint and hint.strip() else []

    for _ in range(max_attempts):
        prompt = build_repair_prompt(
            question=question,
            errors=errors or ["Regenerate with a fresh, distinct question."],
            chunks=chunks,
            accepted_questions=accepted,
            difficulty=difficulty,
            language=language,
        )
        try:
            generated = await llm.generate_structured(prompt=prompt, schema=schema)
        except (ValidationError, StructuredOutputError) as exc:
            errors = [f"Structured output error: {type(exc).__name__}."]
            continue

        if len(generated.questions) != 1:
            errors = [f"Expected exactly 1 replacement question, got {len(generated.questions)}."]
            continue

        candidate = generated.questions[0]
        if type(candidate) is not type(question):
            errors = ["Replacement question changed question type."]
            continue

        cand_errors = validate_question_quality(candidate)
        cand_errors.extend(validate_question_sources(candidate, chunks))
        text_parts = [candidate.text, candidate.explanation]
        if isinstance(candidate, MCQQuestion):
            text_parts.extend(candidate.options)
        else:
            text_parts.extend(candidate.accepted_answers)
        cand_errors.extend(
            validate_language_script(" ".join(text_parts), language=language, source_text=source_text)
        )

        # Semantic duplicate check against accepted questions + existing course questions.
        if not cand_errors and comparison_embeddings:
            cand_vecs = await llm.embed([candidate.text])
            if len(cand_vecs) != 1:
                raise ValueError("Embedding count does not match candidate question count.")
            duplicates = detect_duplicate_questions(
                new_embeddings=cand_vecs,
                existing_embeddings=comparison_embeddings,
                threshold=duplicate_threshold,
            )
            if duplicates:
                cand_errors.append(duplicates[0])

        # Source-specific semantic verification (ONLY cited chunks).
        if not cand_errors and effective_judge is not None:
            cited_chunks = [
                chunk_map[cid]
                for cid in candidate.source_chunk_ids
                if cid in chunk_map
            ]
            verdict = await effective_judge.judge(candidate, cited_chunks)
            if not verdict.supported_by_source:
                cand_errors.append(f"Unsupported by cited source material: {verdict.reason}")
            if not verdict.answer_is_correct:
                cand_errors.append(f"Incorrect answer: {verdict.reason}")

        if not cand_errors:
            return candidate
        errors = cand_errors

    raise ValueError(
        f"Failed to regenerate valid question after {max_attempts} attempt(s). "
        f"Errors: {errors}"
    )