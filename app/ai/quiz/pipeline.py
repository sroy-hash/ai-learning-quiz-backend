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


async def regenerate_question(
    *,
    org_id: UUID,
    question,
    chunks,
    accepted_questions=None,
    difficulty: str = "medium",
    hint: str | None = None,
    language: str = "en",
    llm: LLMClient,
    semantic_judge: QuizSemanticJudgeProtocol | None = None,
    enable_semantic_validation: bool = True,
    max_attempts: int = 2,
):
    """Regenerate a single quiz question while leaving the rest of the quiz unchanged.

    Matches the AI Team Guide interface table entry ``Regenerate question``.
    Enforces exact question type preservation, quality/source/language checks,
    explanation/answer consistency, and bounded retries.
    """
    from pydantic import ValidationError

    from app.ai.quiz.prompts import build_repair_prompt
    from app.ai.quiz.quality import (
        validate_language_script,
        validate_question_quality,
        validate_question_sources,
    )
    from app.ai.quiz.schemas import (
        FillBlankQuestion,
        MCQQuestion,
        select_quiz_schema,
    )

    if difficulty not in {"easy", "medium", "hard"}:
        raise ValueError("Difficulty must be easy, medium or hard.")
    if not chunks:
        raise ValueError("At least one source chunk is required.")

    effective_judge = semantic_judge
    if (
        effective_judge is None
        and enable_semantic_validation
        and isinstance(llm, QuizLLMAdapter)
    ):
        effective_judge = LLMModuleQuizJudge(org_id)

    is_mcq = isinstance(question, MCQQuestion)
    schema = select_quiz_schema(1 if is_mcq else 0, 0 if is_mcq else 1)
    source_text = "\n".join(c.content for c in chunks)
    accepted = list(accepted_questions or [])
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
        except ValidationError as exc:
            errors = [f"Schema validation error: {exc.error_count()} issue(s)."]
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

        if not cand_errors and effective_judge is not None:
            verdict = await effective_judge.judge(candidate, chunks)
            if not verdict.supported_by_source:
                cand_errors.append(f"Unsupported by source material: {verdict.reason}")
            if not verdict.answer_is_correct:
                cand_errors.append(f"Incorrect answer: {verdict.reason}")

        if not cand_errors:
            return candidate
        errors = cand_errors

    raise ValueError(
        f"Failed to regenerate valid question after {max_attempts} attempt(s). "
        f"Errors: {errors}"
    )