import logging
import time
from collections.abc import Iterable, Sequence
from typing import Any
from uuid import UUID

from pydantic import ValidationError

from app.ai.errors import JobRefused
from app.ai.llm.parallel import parallel_calls, run_limited
from app.ai.llm.schemas import StructuredOutputError
from app.ai.quiz.cache import EmbeddingCache, QuizMetrics, SemanticVerdictCache
from app.ai.quiz.dependencies import (
    LLMClient,
    QuizRepository,
    QuizRetriever,
    SourceChunk,
)
from app.ai.quiz.prompts import (
    build_missing_questions_prompt,
    build_quiz_prompt,
    build_repair_prompt,
    select_batch_chunks,
)
from app.ai.quiz.quality import (
    DEFAULT_JUDGE_BATCH_SIZE,
    QuizSemanticJudgeProtocol,
    balance_answer_positions,
    build_question_concept_text,
    cosine_similarity,
    detect_conceptual_duplicates,
    hide_printed_answer,
    make_concept_fingerprint,
    unused_material,
    validate_code_keyword_casing,
    validate_language_script,
    validate_question_counts,
    validate_question_quality,
    validate_question_sources,
    without_example_text,
)
from app.ai.quiz.refs import (
    QuizReferenceMap,
    SourceResolutionError,
    select_compact_quiz_schema,
)
from app.ai.quiz.schemas import (
    FillBlankQuestion,
    GeneratedQuiz,
    MCQQuestion,
    select_quiz_schema,
)
from app.ai.quiz.state import QuizState

logger = logging.getLogger(__name__)

MAX_GENERATION_FORMAT_RETRIES = 1
MAX_MISSING_BATCH_RETRIES = 2
MAX_REPAIR_ATTEMPTS = 2
DEFAULT_REPAIR_MAX_CHUNKS = 4


def _resolve_batch_questions(
    raw_questions: list,
    *,
    expected_type: type[MCQQuestion] | type[FillBlankQuestion] | None,
    ref_map: QuizReferenceMap | None,
    use_short_refs: bool,
    metrics: QuizMetrics | None,
) -> tuple[list[MCQQuestion | FillBlankQuestion], list[str]]:
    """Resolve raw generated questions into canonical UUID-backed models."""
    resolved: list[MCQQuestion | FillBlankQuestion] = []
    errors: list[str] = []

    for item in raw_questions:
        if use_short_refs and ref_map is not None:
            try:
                canonical = ref_map.resolve_question(item)
            except SourceResolutionError as exc:
                if metrics is not None:
                    metrics.source_resolution_failures += 1
                errors.append(str(exc))
                continue
        else:
            canonical = item

        if expected_type is not None and type(canonical) is not expected_type:
            errors.append(
                f"Expected {expected_type.__name__}, received {type(canonical).__name__}."
            )
            continue

        resolved.append(hide_printed_answer(without_example_text(canonical)))

    return resolved, errors


def _hide_used_facts(
    chunks: list[SourceChunk], questions: list[MCQQuestion | FillBlankQuestion], earlier: list[str]
) -> list[SourceChunk]:
    """``earlier``: facts used by the other quizzes of the course."""
    facts = [*earlier, *(build_question_concept_text(q) for q in questions)]
    return [c.model_copy(update={"content": unused_material(c.content, facts)}) for c in chunks] if facts else chunks


def _select_repair_chunks(
    question: MCQQuestion | FillBlankQuestion,
    all_chunks: list[SourceChunk],
    *,
    max_chunks: int = DEFAULT_REPAIR_MAX_CHUNKS,
    avoid_cited: bool = False,
) -> list[SourceChunk]:
    """Return focused chunks for repairing one question.

    When ``avoid_cited`` is True (e.g. for duplicate rejections), deprioritizes
    the rejected question's own cited chunks so the model writes about a fresh fact.
    """
    chunk_map = {c.chunk_id: c for c in all_chunks}
    cited_set = set(question.source_chunk_ids)
    selected: list[SourceChunk] = []
    seen: set = set()

    if not avoid_cited:
        for cid in question.source_chunk_ids:
            chunk = chunk_map.get(cid)
            if chunk is not None and chunk.chunk_id not in seen:
                selected.append(chunk)
                seen.add(chunk.chunk_id)
    else:
        # Prefer uncited chunks first to break duplicate loops.
        for chunk in all_chunks:
            if len(selected) >= max_chunks:
                break
            if chunk.chunk_id not in cited_set and chunk.chunk_id not in seen:
                selected.append(chunk)
                seen.add(chunk.chunk_id)

    for chunk in all_chunks:
        if len(selected) >= max_chunks:
            break
        if chunk.topic_id == question.topic_id and chunk.chunk_id not in seen:
            selected.append(chunk)
            seen.add(chunk.chunk_id)

    for chunk in all_chunks:
        if len(selected) >= max_chunks:
            break
        if chunk.chunk_id not in seen:
            selected.append(chunk)
            seen.add(chunk.chunk_id)

    return selected


async def retrieve_node(
    state: QuizState,
    retriever: QuizRetriever,
    repository: QuizRepository,
) -> dict[str, Any]:
    chunks = await retriever.get_topic_chunks(
        course_id=state["course_id"],
        topic_ids=state["topic_ids"],
    )

    if not chunks:
        raise JobRefused(
            "No learning material was found for the selected topics. Upload a document for them or choose other topics."
        )

    existing_embeddings = await repository.get_existing_question_embeddings(
        course_id=state["course_id"]
    )

    load_facts = getattr(repository, "get_existing_question_facts", None)

    ref_map = QuizReferenceMap(chunks, allowed_topic_ids=state["topic_ids"])

    return {
        "chunks": chunks,
        "ref_map": ref_map,
        "existing_embeddings": existing_embeddings,
        "existing_facts": await load_facts(state["course_id"]) if load_facts else [],
    }


async def generate_node(
    state: QuizState,
    llm: LLMClient,
    *,
    split_mixed_batches: bool = False,
    generation_batch_size: int | None = None,
    use_short_refs: bool = False,
    max_chunks_per_batch: int | None = None,
    max_missing_retries: int = MAX_MISSING_BATCH_RETRIES,
    avoid: Sequence[MCQQuestion | FillBlankQuestion] = (),
) -> dict[str, Any]:
    mcq_count = state["mcq_count"]
    fill_blank_count = state["fill_blank_count"]
    language = state.get("language", "en")
    chunks = state["chunks"]
    ref_map: QuizReferenceMap | None = state.get("ref_map")
    if use_short_refs and ref_map is None:
        ref_map = QuizReferenceMap(chunks, allowed_topic_ids=state["topic_ids"])
    metrics: QuizMetrics | None = state.get("metrics")

    async def _call_with_format_retry(prompt: str, schema, *, batch_label: str):
        last_err: Exception | None = None
        for attempt in range(MAX_GENERATION_FORMAT_RETRIES + 1):
            t0 = time.perf_counter()
            if metrics is not None:
                metrics.generation_calls += 1
            try:
                result = await llm.generate_structured(prompt=prompt, schema=schema)
                if metrics is not None:
                    metrics.batch_durations_seconds.append(
                        {
                            "phase": "generation",
                            "batch": batch_label,
                            "elapsed_seconds": round(time.perf_counter() - t0, 2),
                        }
                    )
                return result
            except (ValidationError, StructuredOutputError) as exc:
                last_err = exc
                if metrics is not None:
                    metrics.generation_failures += 1
                logger.warning(
                    "quiz_generate_format_error batch=%s schema=%s attempt=%d error_type=%s",
                    batch_label,
                    schema.__name__,
                    attempt + 1,
                    type(exc).__name__,
                )
        assert last_err is not None
        raise last_err

    def _schema_for(mcq_n: int, fb_n: int):
        if use_short_refs:
            return select_compact_quiz_schema(mcq_n, fb_n, enforce_exact_length=True)
        return select_quiz_schema(mcq_count=mcq_n, fill_blank_count=fb_n)

    async def _generate_exact_batch(
        *,
        target_mcq: int,
        target_fb: int,
        batch_index: int,
        existing_questions: list[MCQQuestion | FillBlankQuestion],
        own_chunks: list[SourceChunk] | None = None,
    ) -> list[MCQQuestion | FillBlankQuestion]:
        assert (target_mcq > 0) != (target_fb > 0) or (target_mcq > 0 and target_fb > 0)
        is_pure_mcq = target_mcq > 0 and target_fb == 0
        is_pure_fb = target_fb > 0 and target_mcq == 0
        expected_type = (
            MCQQuestion if is_pure_mcq else (FillBlankQuestion if is_pure_fb else None)
        )
        batch_label = (
            f"mcq-{batch_index}"
            if is_pure_mcq
            else (f"fb-{batch_index}" if is_pure_fb else f"mixed-{batch_index}")
        )
        batch_chunks = select_batch_chunks(
            own_chunks or chunks,
            batch_index=0 if own_chunks else batch_index,
            max_chunks=max_chunks_per_batch,
        )
        collected: list[MCQQuestion | FillBlankQuestion] = []
        target_total = target_mcq + target_fb

        for sub_attempt in range(max_missing_retries + 1):
            remaining_mcq = target_mcq - sum(1 for q in collected if isinstance(q, MCQQuestion))
            remaining_fb = target_fb - sum(1 for q in collected if isinstance(q, FillBlankQuestion))
            remaining_total = remaining_mcq + remaining_fb
            if remaining_total <= 0:
                break

            if sub_attempt > 0 and metrics is not None:
                metrics.missing_question_retries += 1

            avoid_fps = [
                make_concept_fingerprint(q)
                for q in [*avoid, *existing_questions, *collected]
            ] or None

            prompt = build_quiz_prompt(
                chunks=_hide_used_facts(
                    batch_chunks, [*avoid, *existing_questions, *collected], state.get("existing_facts", [])
                ),
                mcq_count=remaining_mcq,
                fill_blank_count=remaining_fb,
                difficulty=state["difficulty"],
                language=language,
                ref_map=ref_map if use_short_refs else None,
                avoid_fingerprints=avoid_fps,
            )
            schema = _schema_for(remaining_mcq, remaining_fb)

            try:
                raw_batch = await _call_with_format_retry(
                    prompt, schema, batch_label=f"{batch_label}.{sub_attempt}"
                )
            except (ValidationError, StructuredOutputError):
                # Fall back on exact-length schema mismatch by stopping this sub-attempt;
                # repair_node handles remaining deficits boundedly without duplicating items.
                if sub_attempt >= max_missing_retries:
                    break
                continue

            resolved, res_errors = _resolve_batch_questions(
                list(raw_batch.questions),
                expected_type=expected_type,
                ref_map=ref_map,
                use_short_refs=use_short_refs,
                metrics=metrics,
            )
            if res_errors:
                logger.info(
                    "quiz_batch_resolution_errors batch=%s errors=%s",
                    batch_label,
                    res_errors,
                )

            # Enforce exact typed counts deterministically (trim excess, never duplicate).
            need_mcq = remaining_mcq
            need_fb = remaining_fb
            for q in resolved:
                if isinstance(q, MCQQuestion):
                    if need_mcq > 0:
                        collected.append(q)
                        need_mcq -= 1
                    elif metrics is not None:
                        metrics.excess_questions_trimmed += 1
                elif isinstance(q, FillBlankQuestion):
                    if need_fb > 0:
                        collected.append(q)
                        need_fb -= 1
                    elif metrics is not None:
                        metrics.excess_questions_trimmed += 1

            if len(collected) >= target_total:
                break

        return collected

    if metrics is not None:
        metrics.emit_progress(phase="generation", generated=0, note="Starting generation")

    should_batch = (
        use_short_refs
        or (split_mixed_batches and mcq_count > 0 and fill_blank_count > 0)
        or (generation_batch_size is not None and (mcq_count + fill_blank_count) > generation_batch_size)
    )

    if should_batch:
        plan: list[tuple[int, int]] = []  # how many of each type every batch writes
        for remaining, is_mcq in ((mcq_count, True), (fill_blank_count, False)):
            step = generation_batch_size or remaining
            while remaining > 0:
                size = min(step, remaining)
                plan.append((size, 0) if is_mcq else (0, size))
                remaining -= size

        questions: list[MCQQuestion | FillBlankQuestion] = []

        def report(batch: int) -> None:
            if metrics is not None:
                metrics.emit_progress(phase="generation", generated=len(questions), note=f"Batch {batch + 1} complete")

        if parallel_calls() > 1 and 1 < len(plan) <= len(chunks):
            # A hosted model answers several requests at once. The batches cannot see each other's questions, so
            # every batch gets its own passages.
            written: dict[int, list[MCQQuestion | FillBlankQuestion]] = {}

            async def write(batch: int, mcq_n: int, fb_n: int) -> None:
                written[batch] = await _generate_exact_batch(
                    target_mcq=mcq_n,
                    target_fb=fb_n,
                    batch_index=batch,
                    existing_questions=[],
                    own_chunks=chunks[batch :: len(plan)],
                )

            await run_limited([write(i, mcq_n, fb_n) for i, (mcq_n, fb_n) in enumerate(plan)])
            questions = [q for i in range(len(plan)) for q in written[i]]
            report(len(plan) - 1)
        else:
            for i, (mcq_n, fb_n) in enumerate(plan):
                questions.extend(
                    await _generate_exact_batch(
                        target_mcq=mcq_n, target_fb=fb_n, batch_index=i, existing_questions=questions
                    )
                )
                report(i)

        return {
            "generated_quiz": GeneratedQuiz(questions=questions),
            "ref_map": ref_map,
        }

    # Legacy single-call path when neither batching nor short refs are enabled.
    prompt = build_quiz_prompt(
        chunks=chunks,
        mcq_count=mcq_count,
        fill_blank_count=fill_blank_count,
        difficulty=state["difficulty"],
        language=language,
    )
    schema = select_quiz_schema(mcq_count=mcq_count, fill_blank_count=fill_blank_count)
    raw_quiz = await _call_with_format_retry(prompt, schema, batch_label="single-0")
    return {
        "generated_quiz": GeneratedQuiz(questions=list(raw_quiz.questions)),
        "ref_map": ref_map,
    }


def _cited(questions: Iterable[MCQQuestion | FillBlankQuestion]) -> set[UUID]:
    return {chunk_id for q in questions for chunk_id in q.source_chunk_ids}


async def top_up_node(state: QuizState, llm: LLMClient, **options: Any) -> dict[str, Any]:
    """Once per quiz: replace the questions that no repair could save by new ones about other passages."""
    questions = state["generated_quiz"].questions
    good = [questions[i] for i in state["accepted_indices"]]
    missing_mcq = state["mcq_count"] - sum(isinstance(q, MCQQuestion) for q in good)
    missing_fill = state["fill_blank_count"] - sum(isinstance(q, FillBlankQuestion) for q in good)
    asked = _cited(questions) | state.get("failed_chunks", set())
    unused = [c for c in state["chunks"] if c.chunk_id not in asked]
    logger.info("quiz_top_up kept=%d missing=%d unused_chunks=%d", len(good), missing_mcq + missing_fill, len(unused))
    try:
        fresh = await generate_node(
            {
                **state,
                "mcq_count": missing_mcq,
                "fill_blank_count": missing_fill,
                "chunks": unused or state["chunks"],
            },
            llm,
            avoid=questions,
            **options,
        )
        new = list(fresh["generated_quiz"].questions)
    except (ValidationError, StructuredOutputError):
        new = []
    return {
        "generated_quiz": GeneratedQuiz(questions=[*good, *new]),
        "topped_up": True,
        "refused_questions": {},
        "repair_attempts": MAX_REPAIR_ATTEMPTS - 1,  # the new questions may be mended once
    }


async def validate_node(
    state: QuizState,
    llm: LLMClient,
    *,
    semantic_judge: QuizSemanticJudgeProtocol | None = None,
    judge_batch_size: int = DEFAULT_JUDGE_BATCH_SIZE,
) -> dict[str, Any]:
    quiz = state["generated_quiz"]
    chunks = state["chunks"]
    language = state.get("language", "en")
    source_text = "\n".join(c.content for c in chunks)
    metrics: QuizMetrics | None = state.get("metrics")
    verdict_cache: SemanticVerdictCache | None = state.get("verdict_cache")
    embedding_cache: EmbeddingCache | None = state.get("embedding_cache")

    rejected_questions: dict[int, list[str]] = {}

    # Step 1: Validate exact question counts across the complete quiz.
    count_errors = validate_question_counts(
        quiz=quiz,
        mcq_count=state["mcq_count"],
        fill_blank_count=state["fill_blank_count"],
    )

    chunk_map = {c.chunk_id: c for c in chunks}

    # Step 2: Deterministic structural/source/casing/language checks + semantic cache lookup.
    judge_items: list[tuple[int, MCQQuestion | FillBlankQuestion, list[SourceChunk]]] = []
    cached_verdicts: dict[int, Any] = {}

    for index, question in enumerate(quiz.questions):
        errors = validate_question_quality(question)
        errors.extend(validate_question_sources(question, chunks))
        errors.extend(validate_code_keyword_casing(question, source_text=source_text))

        text_parts = [question.text, question.explanation]
        if isinstance(question, MCQQuestion):
            text_parts.extend(question.options)
        else:
            text_parts.extend(question.accepted_answers)
        errors.extend(
            validate_language_script(
                " ".join(text_parts),
                language=language,
                source_text=source_text,
            )
        )

        if errors:
            rejected_questions[index] = errors
        elif semantic_judge is not None:
            cited_chunks = [
                chunk_map[cid]
                for cid in question.source_chunk_ids
                if cid in chunk_map
            ]
            if verdict_cache is not None:
                cached = verdict_cache.get(question, cited_chunks, language=language)
                if cached is not None:
                    cached_verdicts[index] = cached
                    if metrics is not None:
                        metrics.judge_cache_hits += 1
                    continue
                if metrics is not None:
                    metrics.judge_cache_misses += 1
            judge_items.append((index, question, cited_chunks))

    verdicts: dict[int, Any] = dict(cached_verdicts)

    if judge_items and semantic_judge is not None:
        t0 = time.perf_counter()
        if metrics is not None:
            metrics.judge_calls += 1
        judge_batch_fn = getattr(semantic_judge, "judge_batch", None)
        if callable(judge_batch_fn):
            try:
                fresh_verdicts = await judge_batch_fn(judge_items, batch_size=judge_batch_size)
            except TypeError:
                fresh_verdicts = await judge_batch_fn(judge_items)
        else:
            fresh_verdicts = {
                idx: await semantic_judge.judge(q, cited)
                for idx, q, cited in judge_items
            }
        batch_elapsed = time.perf_counter() - t0
        if metrics is not None:
            metrics.batch_durations_seconds.append(
                {
                    "phase": "validation_judge",
                    "count": len(judge_items),
                    "elapsed_seconds": round(batch_elapsed, 2),
                }
            )
        for index, question, cited_chunks in judge_items:
            verdict = fresh_verdicts[index]
            if verdict_cache is not None:
                verdict_cache.set(question, cited_chunks, language=language, verdict=verdict)
            verdicts[index] = verdict
            logger.info(
                "quiz_semantic_judge index=%d supported=%s correct=%s batch_elapsed=%.2fs reason=%s",
                index,
                verdict.supported_by_source,
                verdict.answer_is_correct,
                batch_elapsed,
                verdict.reason,
            )

    for index, verdict in verdicts.items():
        q_errors: list[str] = []
        if not verdict.supported_by_source:
            q_errors.append(
                f"Question is not supported by source material: {verdict.reason}"
            )
        if not verdict.answer_is_correct:
            q_errors.append(
                f"Marked answer is incorrect according to source material: {verdict.reason}"
            )
        if q_errors:
            rejected_questions[index] = q_errors

    if rejected_questions or count_errors:
        logger.info(
            "quiz_validate_issues attempt=%d count_errors=%s rejected=%s",
            state.get("repair_attempts", 0),
            count_errors,
            rejected_questions,
        )

    # Step 3: Generate question embeddings (using request-scoped cache when present).
    texts = [question.text for question in quiz.questions]
    if embedding_cache is not None:
        prev_hits = embedding_cache.hits
        embeddings, called = await embedding_cache.embed_many(texts, llm.embed)
        if metrics is not None:
            if called:
                metrics.embedding_calls += 1
            metrics.embedding_cache_hits += embedding_cache.hits - prev_hits
    else:
        embeddings = await llm.embed(texts) if texts else []
        if metrics is not None and texts:
            metrics.embedding_calls += 1

    # Step 4: Validate embedding response
    if len(embeddings) != len(quiz.questions):
        raise ValueError("Embedding count does not match question count.")

    all_embeddings = embeddings + state["existing_embeddings"]
    if all_embeddings:
        reference = all_embeddings[0]
        for embedding in all_embeddings:
            cosine_similarity(embedding, reference)

    # Step 5: Select structurally & semantically accepted candidates
    candidate_indices = [
        index
        for index in range(len(quiz.questions))
        if index not in rejected_questions
    ]
    candidate_questions = [quiz.questions[index] for index in candidate_indices]
    candidate_embeddings = [embeddings[index] for index in candidate_indices]

    # Step 6: Detect surface AND conceptual duplicates across the complete quiz
    concept_embeddings: list[list[float]] | None = None
    if len(candidate_questions) > 1:
        concept_texts = [build_question_concept_text(q) for q in candidate_questions]
        if embedding_cache is not None:
            prev_hits = embedding_cache.hits
            raw_concepts, called = await embedding_cache.embed_many(concept_texts, llm.embed)
            if metrics is not None:
                if called:
                    metrics.embedding_calls += 1
                metrics.embedding_cache_hits += embedding_cache.hits - prev_hits
        else:
            raw_concepts = await llm.embed(concept_texts)
            if metrics is not None:
                metrics.embedding_calls += 1
        if len(raw_concepts) == len(candidate_questions):
            concept_embeddings = raw_concepts

    duplicates = detect_conceptual_duplicates(
        questions=candidate_questions,
        text_embeddings=candidate_embeddings,
        existing_embeddings=state["existing_embeddings"],
        concept_embeddings=concept_embeddings,
    )

    if duplicates and metrics is not None:
        metrics.duplicate_failures += len(duplicates)

    if duplicates:
        logger.info("quiz_duplicates attempt=%d reasons=%s", state.get("repair_attempts", 0), duplicates)

    # Step 7: Map duplicate indices to original indices
    for candidate_index, reason in duplicates.items():
        original_index = candidate_indices[candidate_index]
        rejected_questions[original_index] = [reason]

    # Step 8: Collect accepted questions
    accepted_indices = [
        index
        for index in range(len(quiz.questions))
        if index not in rejected_questions
    ]

    if metrics is not None:
        metrics.emit_progress(
            phase="validation",
            generated=len(quiz.questions),
            validated=len(accepted_indices),
            rejected=len(rejected_questions),
            note=f"count_errors={len(count_errors)}",
        )

    return {
        "embeddings": embeddings,
        "accepted_indices": accepted_indices,
        "rejected_questions": rejected_questions,
        "count_errors": count_errors,
    }


async def repair_node(
    state: QuizState,
    llm: LLMClient,
    *,
    use_short_refs: bool = False,
    max_chunks_per_repair: int = DEFAULT_REPAIR_MAX_CHUNKS,
) -> dict[str, Any]:
    if state["repair_attempts"] >= MAX_REPAIR_ATTEMPTS:
        raise ValueError("Maximum repair attempts reached.")

    metrics: QuizMetrics | None = state.get("metrics")
    if metrics is not None:
        metrics.repair_attempts += 1

    ref_map: QuizReferenceMap | None = state.get("ref_map")
    chunks = state["chunks"]
    if use_short_refs and ref_map is None:
        ref_map = QuizReferenceMap(chunks, allowed_topic_ids=state["topic_ids"])

    logger.info(
        "quiz_repair_start attempt=%d rejected=%d count_errors=%s",
        state["repair_attempts"] + 1,
        len(state["rejected_questions"]),
        state["count_errors"],
    )

    quiz = state["generated_quiz"]
    questions = list(quiz.questions)
    accepted_set = set(state["accepted_indices"])
    accepted_questions = [questions[index] for index in state["accepted_indices"]]
    accepted_fingerprints = [make_concept_fingerprint(q) for q in accepted_questions]

    refused_questions = dict(state.get("refused_questions", {}))
    failed_chunks = state.get("failed_chunks", set()) | _cited(questions[i] for i in state["rejected_questions"])

    # Repair ONLY rejected questions, leaving all accepted questions untouched.
    for index, errors in state["rejected_questions"].items():
        rejected_question = questions[index]
        is_mcq = isinstance(rejected_question, MCQQuestion)
        is_duplicate = any(
            marker in e.lower()
            for e in errors
            for marker in ("similar to", "conceptually similar", "same fact", "already printed")
        )
        if is_duplicate:
            earlier = refused_questions.get(index, [])
            refused_questions[index] = earlier if rejected_question in earlier else [*earlier, rejected_question]
        repair_chunks = _select_repair_chunks(
            rejected_question,
            chunks,
            max_chunks=max_chunks_per_repair,
            avoid_cited=is_duplicate,
        )
        if is_duplicate:
            # One passage, another one for each question and attempt: new facts, one topic and a short prompt.
            repair_chunks = [repair_chunks[(index + state["repair_attempts"]) % len(repair_chunks)]]

        prompt = build_repair_prompt(
            question=rejected_question,
            errors=errors,
            chunks=_hide_used_facts(
                repair_chunks,
                [*accepted_questions, *refused_questions.get(index, [])],
                state.get("existing_facts", []),
            )
            if is_duplicate
            else repair_chunks,
            accepted_questions=accepted_questions,
            difficulty=state["difficulty"],
            language=state.get("language", "en"),
            ref_map=ref_map if use_short_refs else None,
            accepted_fingerprints=accepted_fingerprints if use_short_refs else None,
            rejected_duplicates=(
                [make_concept_fingerprint(q) for q in refused_questions[index]] if is_duplicate else None
            ),
        )

        if use_short_refs:
            replacement_schema = select_compact_quiz_schema(
                1 if is_mcq else 0,
                0 if is_mcq else 1,
                enforce_exact_length=True,
            )
        else:
            replacement_schema = (
                select_quiz_schema(1, 0) if is_mcq else select_quiz_schema(0, 1)
            )

        if metrics is not None:
            metrics.generation_calls += 1

        try:
            try:
                replacement_quiz = await llm.generate_structured(
                    prompt=prompt,
                    schema=replacement_schema,
                    temperature=min(0.35 + 0.35 * state["repair_attempts"], 0.8) if is_duplicate else 0.15,
                )
            except TypeError:
                replacement_quiz = await llm.generate_structured(
                    prompt=prompt,
                    schema=replacement_schema,
                )
        except (ValidationError, StructuredOutputError):
            if metrics is not None:
                metrics.generation_failures += 1
            continue

        if len(replacement_quiz.questions) != 1:
            continue

        expected_type = MCQQuestion if is_mcq else FillBlankQuestion
        resolved, _res_errors = _resolve_batch_questions(
            list(replacement_quiz.questions),
            expected_type=expected_type,
            ref_map=ref_map,
            use_short_refs=use_short_refs,
            metrics=metrics,
        )
        if len(resolved) != 1:
            logger.warning("quiz_repair_unusable index=%d errors=%s", index, _res_errors)
            continue

        replacement = resolved[0]
        questions[index] = replacement
        accepted_questions.append(replacement)
        accepted_fingerprints.append(make_concept_fingerprint(replacement))
        if metrics is not None:
            metrics.questions_repaired += 1

    # Remove excessive questions, prioritizing previously accepted ones.
    selected_indices: list[int] = []
    mcq_count = 0
    fill_blank_count = 0
    ordered_indices = sorted(
        range(len(questions)),
        key=lambda idx: idx not in accepted_set,
    )

    for index in ordered_indices:
        question = questions[index]
        if isinstance(question, MCQQuestion):
            if mcq_count < state["mcq_count"]:
                selected_indices.append(index)
                mcq_count += 1
            elif metrics is not None:
                metrics.excess_questions_trimmed += 1
        elif isinstance(question, FillBlankQuestion):
            if fill_blank_count < state["fill_blank_count"]:
                selected_indices.append(index)
                fill_blank_count += 1
            elif metrics is not None:
                metrics.excess_questions_trimmed += 1

    questions = [questions[index] for index in sorted(selected_indices)]

    # Calculate missing questions and generate ONLY those deficits.
    missing_mcqs = state["mcq_count"] - mcq_count
    missing_fill_blanks = state["fill_blank_count"] - fill_blank_count

    if missing_mcqs > 0 or missing_fill_blanks > 0:
        missing_chunks = select_batch_chunks(
            chunks,
            batch_index=state["repair_attempts"] + 1,
            max_chunks=max_chunks_per_repair if use_short_refs else None,
        )
        prompt = build_missing_questions_prompt(
            chunks=missing_chunks,
            mcq_count=missing_mcqs,
            fill_blank_count=missing_fill_blanks,
            difficulty=state["difficulty"],
            existing_questions=questions,
            language=state.get("language", "en"),
            ref_map=ref_map if use_short_refs else None,
            existing_fingerprints=(
                [make_concept_fingerprint(q) for q in questions] if use_short_refs else None
            ),
        )

        if use_short_refs:
            missing_schema = select_compact_quiz_schema(
                missing_mcqs, missing_fill_blanks, enforce_exact_length=True
            )
        else:
            missing_schema = select_quiz_schema(
                mcq_count=missing_mcqs,
                fill_blank_count=missing_fill_blanks,
            )

        if metrics is not None:
            metrics.generation_calls += 1
            metrics.missing_question_retries += 1

        try:
            additional_quiz = await llm.generate_structured(
                prompt=prompt,
                schema=missing_schema,
            )
            resolved, _res_errors = _resolve_batch_questions(
                list(additional_quiz.questions),
                expected_type=None,
                ref_map=ref_map,
                use_short_refs=use_short_refs,
                metrics=metrics,
            )
            for question in resolved:
                if isinstance(question, MCQQuestion) and missing_mcqs > 0:
                    questions.append(question)
                    missing_mcqs -= 1
                elif isinstance(question, FillBlankQuestion) and missing_fill_blanks > 0:
                    questions.append(question)
                    missing_fill_blanks -= 1
        except (ValidationError, StructuredOutputError):
            if metrics is not None:
                metrics.generation_failures += 1

    if metrics is not None:
        metrics.emit_progress(
            phase="repair",
            generated=len(questions),
            validated=len(accepted_set),
            rejected=len(state["rejected_questions"]),
            note=f"attempt={state['repair_attempts'] + 1}",
        )

    return {
        "generated_quiz": GeneratedQuiz(questions=questions),
        "repair_attempts": state["repair_attempts"] + 1,
        "refused_questions": refused_questions,
        "failed_chunks": failed_chunks,
    }


async def save_node(
    state: QuizState,
    repository: QuizRepository,
) -> dict[str, Any]:
    quiz = state["generated_quiz"]
    embeddings = state["embeddings"]

    if state["rejected_questions"]:
        raise ValueError("Cannot save quiz containing rejected questions.")

    if state["count_errors"]:
        raise ValueError("Cannot save quiz with incorrect question counts.")

    if not quiz.questions:
        raise ValueError("Cannot save an empty quiz.")

    if len(embeddings) != len(quiz.questions):
        raise ValueError("Embedding count does not match question count.")

    if state["accepted_indices"] != list(range(len(quiz.questions))):
        raise ValueError("Not all questions have passed validation.")

    quiz = quiz.model_copy(update={"questions": balance_answer_positions(quiz.questions)})

    # Defense-in-depth: never persist a question with structural/answer mismatches.
    for index, question in enumerate(quiz.questions):
        final_errors = validate_question_quality(question)
        if final_errors:
            raise ValueError(
                f"Cannot save quiz: question {index} failed final validation: {final_errors}"
            )

    quiz_id = await repository.save_quiz(
        course_id=state["course_id"],
        created_by=state["created_by"],
        difficulty=state["difficulty"],
        quiz=quiz,
        embeddings=embeddings,
    )

    return {"quiz_id": quiz_id}
