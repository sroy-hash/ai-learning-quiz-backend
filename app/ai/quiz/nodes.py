import logging
import time
from typing import Any

from app.ai.llm.schemas import StructuredOutputError
from app.ai.quiz.state import QuizState
from app.ai.quiz.dependencies import LLMClient
from app.ai.quiz.prompts import (
    build_missing_questions_prompt,
    build_quiz_prompt,
    build_repair_prompt,
)
from app.ai.quiz.schemas import (
    GeneratedQuiz,
    MCQQuestion,
    FillBlankQuestion,
    select_quiz_schema,
)

from app.ai.quiz.dependencies import (
    QuizRetriever,
    QuizRepository
)

from app.ai.quiz.quality import (
    DEFAULT_JUDGE_BATCH_SIZE,
    QuizSemanticJudgeProtocol,
    build_question_concept_text,
    detect_conceptual_duplicates,
    validate_code_keyword_casing,
    validate_language_script,
    validate_question_quality,
    validate_question_sources,
    validate_question_counts,
    cosine_similarity,
    detect_duplicate_questions
)

from pydantic import ValidationError

logger = logging.getLogger(__name__)


async def retrieve_node(
    state: QuizState,
    retriever: QuizRetriever,
    repository: QuizRepository
) -> dict[str, Any]:

    chunks = await retriever.get_topic_chunks(
        course_id=state["course_id"],
        topic_ids=state["topic_ids"]
    )

    if not chunks:
        raise ValueError(
            "No learning material found for the selected topics."
        )

    existing_embeddings = (
        await repository.get_existing_question_embeddings(
            course_id=state["course_id"]
        )
    )

    return {
        "chunks": chunks,
        "existing_embeddings": existing_embeddings
    }


MAX_GENERATION_FORMAT_RETRIES = 1


async def generate_node(
    state: QuizState,
    llm: LLMClient,
    *,
    split_mixed_batches: bool = False,
    generation_batch_size: int | None = None,
) -> dict[str, Any]:

    mcq_count = state["mcq_count"]
    fill_blank_count = state["fill_blank_count"]
    language = state.get("language", "en")

    async def _call_with_format_retry(prompt: str, schema):
        last_err: Exception | None = None
        for attempt in range(MAX_GENERATION_FORMAT_RETRIES + 1):
            try:
                return await llm.generate_structured(prompt=prompt, schema=schema)
            except (ValidationError, StructuredOutputError) as exc:
                last_err = exc
                logger.warning(
                    "quiz_generate_format_error schema=%s attempt=%d error_type=%s",
                    schema.__name__,
                    attempt + 1,
                    type(exc).__name__,
                )
        assert last_err is not None
        raise last_err

    async def _generate_typed_batches(total_mcq: int, total_fb: int) -> list:
        questions: list = []
        if total_mcq > 0:
            step = generation_batch_size or total_mcq
            remaining = total_mcq
            while remaining > 0:
                size = min(step, remaining)
                prompt = build_quiz_prompt(
                    chunks=state["chunks"],
                    mcq_count=size,
                    fill_blank_count=0,
                    difficulty=state["difficulty"],
                    language=language,
                )
                batch = await _call_with_format_retry(
                    prompt, select_quiz_schema(mcq_count=size, fill_blank_count=0)
                )
                questions.extend(batch.questions)
                remaining -= size
        if total_fb > 0:
            step = generation_batch_size or total_fb
            remaining = total_fb
            while remaining > 0:
                size = min(step, remaining)
                prompt = build_quiz_prompt(
                    chunks=state["chunks"],
                    mcq_count=0,
                    fill_blank_count=size,
                    difficulty=state["difficulty"],
                    language=language,
                )
                batch = await _call_with_format_retry(
                    prompt, select_quiz_schema(mcq_count=0, fill_blank_count=size)
                )
                questions.extend(batch.questions)
                remaining -= size
        return questions

    if (split_mixed_batches and mcq_count > 0 and fill_blank_count > 0) or (
        generation_batch_size is not None and (mcq_count + fill_blank_count) > generation_batch_size
    ):
        return {
            "generated_quiz": GeneratedQuiz(
                questions=await _generate_typed_batches(mcq_count, fill_blank_count)
            )
        }

    prompt = build_quiz_prompt(
        chunks=state["chunks"],
        mcq_count=mcq_count,
        fill_blank_count=fill_blank_count,
        difficulty=state["difficulty"],
        language=language,
    )

    schema = select_quiz_schema(
        mcq_count=mcq_count,
        fill_blank_count=fill_blank_count,
    )

    raw_quiz = await _call_with_format_retry(prompt, schema)

    generated_quiz = GeneratedQuiz(
        questions=list(raw_quiz.questions)
    )

    return {
        "generated_quiz": generated_quiz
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

    rejected_questions = {}

    # Step 1: Validate question counts
    count_errors = validate_question_counts(
        quiz=quiz,
        mcq_count=state["mcq_count"],
        fill_blank_count=state["fill_blank_count"]
    )

    chunk_map = {c.chunk_id: c for c in chunks}

    # Step 2: Validate individual questions (deterministic + language + optional batched semantic judge)
    judge_items: list[tuple[int, MCQQuestion | FillBlankQuestion, list]] = []

    for index, question in enumerate(quiz.questions):

        errors = validate_question_quality(question)

        errors.extend(
            validate_question_sources(
                question,
                chunks
            )
        )

        errors.extend(
            validate_code_keyword_casing(
                question,
                source_text=source_text,
            )
        )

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
            # Verify grounding strictly against ONLY the chunks cited by this question.
            cited_chunks = [
                chunk_map[cid]
                for cid in question.source_chunk_ids
                if cid in chunk_map
            ]
            judge_items.append((index, question, cited_chunks))

    if judge_items and semantic_judge is not None:
        t0 = time.perf_counter()
        judge_batch_fn = getattr(semantic_judge, "judge_batch", None)
        if callable(judge_batch_fn):
            try:
                verdicts = await judge_batch_fn(judge_items, batch_size=judge_batch_size)
            except TypeError:
                verdicts = await judge_batch_fn(judge_items)
        else:
            verdicts = {
                idx: await semantic_judge.judge(q, cited)
                for idx, q, cited in judge_items
            }
        batch_elapsed = time.perf_counter() - t0
        for index, _question, _cited in judge_items:
            verdict = verdicts[index]
            logger.info(
                "quiz_semantic_judge index=%d supported=%s correct=%s batch_elapsed=%.2fs reason=%s",
                index,
                verdict.supported_by_source,
                verdict.answer_is_correct,
                batch_elapsed,
                verdict.reason,
            )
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

    # Step 3: Generate question embeddings
    texts = [
        question.text
        for question in quiz.questions
    ]

    embeddings = await llm.embed(texts) if texts else []

    # Step 4: Validate embedding response
    if len(embeddings) != len(quiz.questions):
        raise ValueError(
            "Embedding count does not match question count."
        )

    all_embeddings = (
        embeddings + state["existing_embeddings"]
    )

    if all_embeddings:

        reference = all_embeddings[0]

        for embedding in all_embeddings:
            cosine_similarity(embedding, reference)

    # Step 5: Select structurally acceptable candidates
    candidate_indices = [
        index
        for index in range(len(quiz.questions))
        if index not in rejected_questions
    ]

    candidate_questions = [
        quiz.questions[index]
        for index in candidate_indices
    ]

    candidate_embeddings = [
        embeddings[index]
        for index in candidate_indices
    ]

    # Step 6: Detect surface AND conceptual duplicates (MCQ<->MCQ, FB<->FB, MCQ<->FB)
    concept_embeddings: list[list[float]] | None = None
    if len(candidate_questions) > 1:
        concept_texts = [build_question_concept_text(q) for q in candidate_questions]
        raw_concepts = await llm.embed(concept_texts)
        if len(raw_concepts) == len(candidate_questions):
            concept_embeddings = raw_concepts

    duplicates = detect_conceptual_duplicates(
        questions=candidate_questions,
        text_embeddings=candidate_embeddings,
        existing_embeddings=state["existing_embeddings"],
        concept_embeddings=concept_embeddings,
    )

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

    # Step 9: Return updated state
    return {
        "embeddings": embeddings,
        "accepted_indices": accepted_indices,
        "rejected_questions": rejected_questions,
        "count_errors": count_errors
    }


MAX_REPAIR_ATTEMPTS = 2


async def repair_node(
    state: QuizState,
    llm: LLMClient
) -> dict[str, Any]:

    if state["repair_attempts"] >= MAX_REPAIR_ATTEMPTS:
        raise ValueError("Maximum repair attempts reached.")

    logger.info(
        "quiz_repair_start attempt=%d rejected=%d count_errors=%s",
        state["repair_attempts"] + 1,
        len(state["rejected_questions"]),
        state["count_errors"],
    )

    quiz = state["generated_quiz"]
    questions = list(quiz.questions)

    accepted_questions = [
        questions[index]
        for index in state["accepted_indices"]
    ]

    # Repair rejected questions
    for index, errors in state["rejected_questions"].items():

        rejected_question = questions[index]

        prompt = build_repair_prompt(
            question=rejected_question,
            errors=errors,
            chunks=state["chunks"],
            accepted_questions=accepted_questions,
            difficulty=state["difficulty"],
            language=state.get("language", "en"),
        )

        replacement_schema = (
            select_quiz_schema(1, 0)
            if isinstance(rejected_question, MCQQuestion)
            else select_quiz_schema(0, 1)
        )

        try:
            replacement_quiz = await llm.generate_structured(
                prompt=prompt,
                schema=replacement_schema
            )
        except (ValidationError, StructuredOutputError):
            continue

        if len(replacement_quiz.questions) != 1:
            continue

        replacement = replacement_quiz.questions[0]

        if type(replacement) is not type(rejected_question):
            continue

        questions[index] = replacement
        accepted_questions.append(replacement)

    # Remove excessive questions, prioritizing previously accepted ones
    selected_indices = []

    mcq_count = 0
    fill_blank_count = 0

    accepted_set = set(state["accepted_indices"])

    ordered_indices = sorted(
        range(len(questions)),
        key=lambda index: index not in accepted_set
    )

    for index in ordered_indices:

        question = questions[index]

        if isinstance(question, MCQQuestion):

            if mcq_count < state["mcq_count"]:
                selected_indices.append(index)
                mcq_count += 1

        elif isinstance(question, FillBlankQuestion):

            if fill_blank_count < state["fill_blank_count"]:
                selected_indices.append(index)
                fill_blank_count += 1

    questions = [
        questions[index]
        for index in sorted(selected_indices)
    ]

    # Calculate missing questions
    missing_mcqs = state["mcq_count"] - mcq_count

    missing_fill_blanks = (
        state["fill_blank_count"] - fill_blank_count
    )

    # Generate missing questions
    if missing_mcqs > 0 or missing_fill_blanks > 0:

        prompt = build_missing_questions_prompt(
            chunks=state["chunks"],
            mcq_count=missing_mcqs,
            fill_blank_count=missing_fill_blanks,
            difficulty=state["difficulty"],
            existing_questions=questions,
            language=state.get("language", "en"),
        )

        missing_schema = select_quiz_schema(
            mcq_count=missing_mcqs,
            fill_blank_count=missing_fill_blanks,
        )

        try:

            additional_quiz = await llm.generate_structured(
                prompt=prompt,
                schema=missing_schema
            )

            for question in additional_quiz.questions:

                if isinstance(question, MCQQuestion):

                    if missing_mcqs > 0:
                        questions.append(question)
                        missing_mcqs -= 1

                elif isinstance(question, FillBlankQuestion):

                    if missing_fill_blanks > 0:
                        questions.append(question)
                        missing_fill_blanks -= 1

        except (ValidationError, StructuredOutputError):
            pass

    return {
        "generated_quiz": GeneratedQuiz(
            questions=questions
        ),
        "repair_attempts": state["repair_attempts"] + 1
    }



async def save_node(
    state: QuizState,
    repository: QuizRepository
) -> dict[str, Any]:

    quiz = state["generated_quiz"]
    embeddings = state["embeddings"]

    if state["rejected_questions"]:
        raise ValueError(
            "Cannot save quiz containing rejected questions."
        )

    if state["count_errors"]:
        raise ValueError(
            "Cannot save quiz with incorrect question counts."
        )

    if not quiz.questions:
        raise ValueError(
            "Cannot save an empty quiz."
        )

    if len(embeddings) != len(quiz.questions):
        raise ValueError(
            "Embedding count does not match question count."
        )

    if state["accepted_indices"] != list(range(len(quiz.questions))):
        raise ValueError(
            "Not all questions have passed validation."
        )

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
        embeddings=embeddings
    )

    return {
        "quiz_id": quiz_id
    }