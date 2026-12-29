import logging
from uuid import UUID

from app.ai.errors import JobRefused
from app.ai.quiz.cache import EmbeddingCache, QuizMetrics, SemanticVerdictCache
from app.ai.quiz.dependencies import LLMClient, QuizRepository, QuizRetriever
from app.ai.quiz.llm_adapter import QuizLLMAdapter
from app.ai.quiz.quality import (
    DEFAULT_JUDGE_BATCH_SIZE,
    LLMModuleQuizJudge,
    QuizSemanticJudgeProtocol,
)
from app.ai.quiz.state import QuizState

logger = logging.getLogger(__name__)

CHUNKS_PER_REWRITE = 3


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
    use_short_refs: bool | None = None,
    max_chunks_per_batch: int | None = None,
    metrics: QuizMetrics | None = None,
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

    is_real_adapter = isinstance(llm, QuizLLMAdapter)
    effective_short_refs = is_real_adapter if use_short_refs is None else use_short_refs

    effective_judge = semantic_judge
    if (
        effective_judge is None
        and enable_semantic_validation
        and is_real_adapter
    ):
        effective_judge = LLMModuleQuizJudge(course_id, batch_size=judge_batch_size)

    judge_id = type(effective_judge).__name__ if effective_judge is not None else "none"
    verdict_cache = SemanticVerdictCache(judge_id=judge_id)
    embedding_cache = EmbeddingCache()
    if metrics is not None:
        metrics.requested_mcq = mcq_count
        metrics.requested_fill_blank = fill_blank_count

    initial_state: QuizState = {
        "course_id": course_id,
        "created_by": created_by,
        "topic_ids": topic_ids,
        "mcq_count": mcq_count,
        "fill_blank_count": fill_blank_count,
        "difficulty": difficulty,
        "language": language,
        "repair_attempts": 0,
        "verdict_cache": verdict_cache,
        "embedding_cache": embedding_cache,
        "metrics": metrics,
    }

    graph = build_quiz_graph(
        retriever=retriever,
        llm=llm,
        repository=repository,
        split_mixed_batches=split_mixed_batches,
        generation_batch_size=generation_batch_size,
        judge_batch_size=judge_batch_size,
        semantic_judge=effective_judge,
        use_short_refs=effective_short_refs,
        max_chunks_per_batch=max_chunks_per_batch,
    )

    try:
        final_state = await graph.ainvoke(initial_state)
    finally:
        if metrics is not None and is_real_adapter:
            metrics.prompt_tokens = getattr(llm, "prompt_tokens", 0)
            metrics.completion_tokens = getattr(llm, "completion_tokens", 0)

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
    max_attempts: int = 3,
    duplicate_threshold: float = 0.90,
    judge_batch_size: int = DEFAULT_JUDGE_BATCH_SIZE,
    use_short_refs: bool | None = None,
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
        make_concept_fingerprint,
        validate_language_script,
        validate_question_quality,
        validate_question_sources,
    )
    from app.ai.quiz.refs import (
        QuizReferenceMap,
        SourceResolutionError,
        select_compact_quiz_schema,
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

    is_real_adapter = isinstance(llm, QuizLLMAdapter)
    effective_short_refs = is_real_adapter if use_short_refs is None else use_short_refs
    ref_map = QuizReferenceMap(chunks) if effective_short_refs else None

    effective_judge = semantic_judge
    if (
        effective_judge is None
        and enable_semantic_validation
        and is_real_adapter
    ):
        effective_judge = LLMModuleQuizJudge(course_id, batch_size=judge_batch_size)

    is_mcq = isinstance(question, MCQQuestion)
    if effective_short_refs:
        schema = select_compact_quiz_schema(
            1 if is_mcq else 0, 0 if is_mcq else 1, enforce_exact_length=True
        )
    else:
        schema = select_quiz_schema(1 if is_mcq else 0, 0 if is_mcq else 1)
    chunk_map = {c.chunk_id: c for c in chunks}
    source_text = "\n".join(c.content for c in chunks)
    accepted = list(accepted_questions or [])
    accepted_fps = [make_concept_fingerprint(q) for q in accepted] if effective_short_refs else None

    # Pre-embed accepted quiz questions + combine with existing course embeddings.
    comparison_embeddings: list[list[float]] = list(existing_embeddings or [])
    if accepted:
        accepted_vecs = await llm.embed([q.text for q in accepted])
        if len(accepted_vecs) != len(accepted):
            raise ValueError("Embedding count does not match accepted question count.")
        comparison_embeddings.extend(accepted_vecs)

    hinted = bool(hint and hint.strip())
    wish = [f"Trainer hint: {hint.strip()}"] if hinted else []
    errors: list[str] = []
    if not hinted:
        # Without a wish the trainer wants another question, not the same one in other words.
        comparison_embeddings.extend(await llm.embed([question.text]))

    # A few passages per try, others each time. With a hint the question's own passage comes first; without one,
    # the passages no question of the quiz uses.
    own = set(question.source_chunk_ids)
    used = own | {cid for q in accepted for cid in q.source_chunk_ids}
    order = sorted(chunks, key=lambda c: c.chunk_id not in own if hinted else c.chunk_id in used)
    all_chunks = chunks

    for attempt in range(max_attempts):
        first = attempt * CHUNKS_PER_REWRITE % len(order)
        chunks = (order[first:] + order[:first])[:CHUNKS_PER_REWRITE]
        prompt = build_repair_prompt(
            question=question,
            errors=[*wish, *errors] or ["Regenerate with a fresh, distinct question."],
            chunks=chunks,
            accepted_questions=accepted,
            difficulty=difficulty,
            language=language,
            ref_map=ref_map,
            accepted_fingerprints=accepted_fps,
            rejected_duplicates=None if hinted or accepted_fps is None else [make_concept_fingerprint(question)],
        )
        try:
            generated = await llm.generate_structured(prompt=prompt, schema=schema)
        except (ValidationError, StructuredOutputError) as exc:
            errors = [f"Structured output error: {type(exc).__name__}."]
            continue

        if len(generated.questions) != 1:
            errors = [f"Expected exactly 1 replacement question, got {len(generated.questions)}."]
            continue

        raw_candidate = generated.questions[0]
        if ref_map is not None:
            try:
                candidate = ref_map.resolve_question(raw_candidate)
            except SourceResolutionError as exc:
                errors = [str(exc)]
                continue
        else:
            candidate = raw_candidate

        if type(candidate) is not type(question):
            errors = ["Replacement question changed question type."]
            continue

        cand_errors = validate_question_quality(candidate)
        cand_errors.extend(validate_question_sources(candidate, all_chunks))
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

    logger.warning("question_not_regenerated attempts=%d errors=%s", max_attempts, errors)
    raise JobRefused(
        "The AI could not write a new question that passes all checks. The old question was kept. "
        "Try again with a hint, or edit the question yourself."
    )
