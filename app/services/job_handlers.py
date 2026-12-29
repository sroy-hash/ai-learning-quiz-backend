"""Unified ``ai_jobs`` dispatcher mapping all 5 job types to ``app.ai`` entry points.

Constructs real SQLAlchemy repository adapters from ``session_factory`` so
persisted ``ai_jobs.payload`` rows contain only JSON-serializable IDs and
request parameters — never Python repository instances or callables.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.assignments.schemas import AssignmentTask, GeneratedAssignment, RubricCriterion, task_text
from app.ai.errors import JobRefused
from app.ai.mcp_server.backend_adapters import SQLTopicChunkRepository
from app.ai.quiz.quality import options_differ_in_length
from app.ai.quiz.schemas import FillBlankQuestion, MCQQuestion
from app.ai.retrieval.topic_adapter import TopicRetrieverAdapter
from app.models.assignments import Assignment, AssignmentCriterion, Submission
from app.models.content import EMBEDDING_DIM
from app.models.platform import EvalCase, EvaluationRun
from app.models.quizzes import Question, QuestionSource, Quiz
from app.repositories.ai_adapters import (
    SQLAssignmentRepository,
    SQLIngestionChunkRepository,
    SQLIngestionDocumentRepository,
    SQLQuizRepository,
)
from app.repositories.evaluation import save_evaluation_result
from app.services.courses import topic_scope

logger = logging.getLogger(__name__)

JobHandler = Callable[[dict[str, Any], UUID | None, UUID | None], Awaitable[dict[str, Any]]]

_REQUIRED_JOB_TYPES = (
    "ingest",
    "quiz_generation",
    "assignment_generation",
    "grading",
    "evaluation",
)


class _SessionTopicRetriever:
    """Short-lived-session wrapper around ``SQLTopicChunkRepository``."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession], document_ids: list[UUID] | None = None) -> None:
        self._session_factory = session_factory
        self._document_ids = document_ids or []

    async def get_topic_chunks(self, course_id: UUID, topic_ids: list[UUID]):
        async with self._session_factory() as session:
            adapter = TopicRetrieverAdapter(SQLTopicChunkRepository(session, self._document_ids))
            return await adapter.get_topic_chunks(course_id, topic_ids)


class _SessionChunkRepository:
    """Concurrency-safe wrapper giving each parallel search its own ``AsyncSession``.

    Required because ``RetrievalPipeline`` executes ``keyword_search`` and
    ``semantic_search`` via ``asyncio.gather()``, and ``asyncpg`` forbids
    concurrent operations on a single connection.
    """

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def keyword_search(self, *, course_id: UUID, query: str, limit: int = 20):
        from app.ai.retrieval.repository import ChunkRepository

        async with self._session_factory() as session:
            return await ChunkRepository(session).keyword_search(
                course_id=course_id, query=query, limit=limit
            )

    async def semantic_search(self, *, course_id: UUID, query_embedding, limit: int = 20):
        from app.ai.retrieval.repository import ChunkRepository

        async with self._session_factory() as session:
            return await ChunkRepository(session).semantic_search(
                course_id=course_id, query_embedding=query_embedding, limit=limit
            )


def _orm_question_to_schema(q: Question, source_chunk_ids: list[UUID]) -> MCQQuestion | FillBlankQuestion:
    """A question written by hand may have no topic, explanation or source; stand-ins take their place."""
    if q.type == "mcq":
        return MCQQuestion(
            type="mcq",
            text=q.text,
            options=list(q.options or []),
            correct_index=int(q.correct_index or 0),
            explanation=q.explanation or "-",
            topic_id=q.topic_id or q.course_id,
            source_chunk_ids=source_chunk_ids or [q.id],
        )
    return FillBlankQuestion(
        type="fill_blank",
        text=q.text,
        accepted_answers=list(q.accepted_answers or []),
        explanation=q.explanation or "-",
        topic_id=q.topic_id or q.course_id,
        source_chunk_ids=source_chunk_ids or [q.id],
    )


def _question_content(q: Question) -> tuple:
    return (q.text, q.options, q.correct_index, q.accepted_answers, q.explanation, q.topic_id)


async def _missing_questions(sf: async_sessionmaker[AsyncSession], quiz_id: UUID, wanted: int) -> list[str]:
    """Tells the trainer when questions were dropped because they failed the checks."""
    async with sf() as session:
        made = await session.scalar(select(func.count()).select_from(Question).where(Question.quiz_id == quiz_id))
    if not made or made >= wanted:
        return []
    return [f"{made} of {wanted} questions passed the checks. Add the others by hand, or upload more material."]


async def _uneven_options(sf: async_sessionmaker[AsyncSession], quiz_id: UUID) -> list[str]:
    """Tells the trainer when an option's length may give the answer away."""
    async with sf() as session:
        stmt = select(Question.position, Question.options).where(Question.quiz_id == quiz_id, Question.type == "mcq")
        rows = (await session.execute(stmt.order_by(Question.position))).all()
    uneven = [str(position) for position, options in rows if options_differ_in_length(options)]
    if not uneven:
        return []
    return [f"Answer options differ a lot in length in question(s) {', '.join(uneven)}. Please review them."]


def _grading_tasks(raw_tasks: list[Any] | None, title: str, instructions: str) -> list[AssignmentTask]:
    """Tasks for the grader. Rows not made by the generator may be plain text, incomplete, or have no tasks at all."""
    def partial(task_title: str, prompt: str, points: list[str] | None = None) -> AssignmentTask:
        return AssignmentTask.model_construct(
            title=task_title, prompt=prompt, expected_solution_points=points or [], max_marks=None,
            topic_id=UUID(int=0), source_chunk_ids=[],
        )

    tasks = []
    for position, raw in enumerate(raw_tasks or [], start=1):
        try:
            tasks.append(AssignmentTask.model_validate(raw))
        except ValidationError:
            points = raw.get("expected_solution_points") if isinstance(raw, dict) else None
            tasks.append(partial(*task_text(raw, position), points if isinstance(points, list) else None))
    return tasks or [partial(title, instructions)]


def _require_created_by(created_by: UUID | None, job_type: str) -> UUID:
    if created_by is None:
        raise ValueError(f"{job_type} job requires a valid created_by user UUID.")
    return created_by


def _parse_quiz_counts(payload: dict[str, Any]) -> tuple[int, int]:
    counts = payload.get("question_counts")
    if isinstance(counts, dict):
        return int(counts.get("mcq", 0)), int(counts.get("fill_blank", 0))
    return int(payload.get("mcq_count", 0)), int(payload.get("fill_blank_count", 0))


def build_default_handlers(
    session_factory: async_sessionmaker[AsyncSession] | None = None,
    *,
    quiz_llm_factory: Callable[[UUID], Any] | None = None,
    assignment_llm_factory: Callable[[UUID], Any] | None = None,
    tutor_llm_factory: Callable[[str], Any] | None = None,
    grounding_checker_factory: Callable[[str], Any] | None = None,
    embedding_fn: Callable[..., Awaitable[Any]] | None = None,
    quiz_semantic_judge_factory: Callable[[UUID], Any] | None = None,
) -> dict[str, JobHandler]:
    """Build the canonical handler map for all 5 ``01_schema.sql`` job types."""

    def _sf() -> async_sessionmaker[AsyncSession]:
        if session_factory is None:
            raise RuntimeError("Worker session_factory is required to execute persisted jobs.")
        return session_factory

    async def handle_ingest(
        payload: dict[str, Any],
        created_by: UUID | None,
        job_id: UUID | None = None,
    ) -> dict[str, Any]:
        from app.ai.guardrails.classifier import LLMInjectionClassifier
        from app.ai.ingestion.pipeline import ingest_document
        from app.ai.llm.config import settings as ai_settings

        sf = _sf()
        document_id = str(UUID(str(payload["document_id"])))
        doc_repo = SQLIngestionDocumentRepository(sf)
        chunk_repo = SQLIngestionChunkRepository(sf)

        result = await ingest_document(
            document_id,
            doc_repo=doc_repo,
            chunk_repo=chunk_repo,
            chunk_tokens=ai_settings.chunk_tokens,
            chunk_overlap=ai_settings.chunk_overlap,
            injection_classifier=(
                LLMInjectionClassifier() if embedding_fn is None and ai_settings.upload_check_enabled else None
            ),
        )
        return result.model_dump(mode="json")

    async def _handle_regenerate_question(
        payload: dict[str, Any],
        sf: async_sessionmaker[AsyncSession],
    ) -> dict[str, Any]:
        from app.ai.quiz.llm_adapter import QuizLLMAdapter
        from app.ai.quiz.pipeline import regenerate_question

        quiz_id = UUID(str(payload["quiz_id"]))
        question_id = UUID(str(payload["question_id"]))
        hint = payload.get("hint")

        async with sf() as session:
            quiz = await session.get(Quiz, quiz_id)
            if quiz is None:
                raise JobRefused("This quiz no longer exists.")
            if quiz.status != "draft":
                raise JobRefused("Only questions of a draft can be rewritten. Unpublish the quiz first.")
            target = await session.get(Question, question_id)
            if target is None or target.quiz_id != quiz_id:
                raise JobRefused("This question is no longer in the quiz.")
            before = _question_content(target)
            course_id = quiz.course_id
            difficulty = target.difficulty or quiz.difficulty

            siblings = list(
                (
                    await session.execute(
                        select(Question).where(Question.quiz_id == quiz_id).order_by(Question.position.asc())
                    )
                )
                .scalars()
                .all()
            )
            q_ids = [s.id for s in siblings]
            src_rows = (
                await session.execute(
                    select(QuestionSource).where(QuestionSource.question_id.in_(q_ids))
                )
            ).scalars().all()
            sources_by_q: dict[UUID, list[UUID]] = {}
            for sr in src_rows:
                sources_by_q.setdefault(sr.question_id, []).append(sr.chunk_id)

            target_schema = _orm_question_to_schema(target, sources_by_q.get(target.id, []))
            accepted_schemas = [
                _orm_question_to_schema(s, sources_by_q.get(s.id, []))
                for s in siblings
                if s.id != target.id
            ]
            existing_embs_stmt = select(Question.embedding).where(
                Question.course_id == course_id,
                Question.id != target.id,
                Question.embedding.is_not(None),
            )
            existing_embeddings = [
                list(vec)
                for vec in (await session.execute(existing_embs_stmt)).scalars().all()
                if vec is not None
            ]
            topic_ids = await topic_scope(session, course_id, [target.topic_id] if target.topic_id else [])

        retriever = _SessionTopicRetriever(sf)
        chunks = await retriever.get_topic_chunks(course_id, topic_ids)
        if not chunks:
            raise JobRefused("There is no ready learning material for the topic of this question.")

        llm = quiz_llm_factory(course_id) if quiz_llm_factory else QuizLLMAdapter(course_id)
        judge = quiz_semantic_judge_factory(course_id) if quiz_semantic_judge_factory else None

        replacement = await regenerate_question(
            course_id=course_id,
            question=target_schema,
            chunks=chunks,
            accepted_questions=accepted_schemas,
            existing_embeddings=existing_embeddings,
            difficulty=difficulty,
            hint=hint,
            language=str(payload.get("language", "en")),
            llm=llm,
            semantic_judge=judge,
        )
        new_emb = (await llm.embed([replacement.text]))[0]
        if len(new_emb) != EMBEDDING_DIM:
            raise ValueError(
                f"Question embedding dimension mismatch: database requires {EMBEDDING_DIM}, got {len(new_emb)}."
            )

        async with sf() as session:
            # Locked, so a publish or a save by the trainer happens either before this check or after the commit.
            quiz = await session.get(Quiz, quiz_id, with_for_update=True)
            target = await session.get(Question, question_id, with_for_update=True)
            if quiz is None or target is None or target.quiz_id != quiz_id:
                raise JobRefused("This question is no longer in the quiz.")
            if quiz.status != "draft":
                raise JobRefused("The quiz was published while the AI was writing. The question was not changed.")
            if _question_content(target) != before:
                raise JobRefused("You changed the question while the AI was writing. Your version was kept.")
            target.text = replacement.text
            target.topic_id = replacement.topic_id if replacement.topic_id != course_id else None
            target.options = list(replacement.options) if isinstance(replacement, MCQQuestion) else None
            target.correct_index = replacement.correct_index if isinstance(replacement, MCQQuestion) else None
            target.accepted_answers = (
                list(replacement.accepted_answers) if isinstance(replacement, FillBlankQuestion) else None
            )
            target.explanation = replacement.explanation
            target.embedding = new_emb
            await session.execute(delete(QuestionSource).where(QuestionSource.question_id == target.id))
            for chunk_id in dict.fromkeys(replacement.source_chunk_ids):
                session.add(QuestionSource(question_id=target.id, chunk_id=chunk_id))
            await session.commit()

        return {"quiz_id": str(quiz_id), "question_id": str(question_id), "regenerated": True}

    async def handle_quiz_generation(
        payload: dict[str, Any],
        created_by: UUID | None,
        job_id: UUID | None = None,
    ) -> dict[str, Any]:
        sf = _sf()
        if payload.get("quiz_id") and payload.get("question_id"):
            return await _handle_regenerate_question(payload, sf)

        from app.ai.quiz.llm_adapter import QuizLLMAdapter
        from app.ai.quiz.pipeline import generate_quiz

        user_id = _require_created_by(created_by, "quiz_generation")
        course_id = UUID(str(payload["course_id"]))
        topic_ids = [UUID(str(t)) for t in payload["topic_ids"]]
        mcq_count, fill_blank_count = _parse_quiz_counts(payload)

        retriever = _SessionTopicRetriever(sf, [UUID(str(d)) for d in payload.get("document_ids", [])])
        repository = SQLQuizRepository(sf, title=payload.get("title"))
        llm = quiz_llm_factory(course_id) if quiz_llm_factory else QuizLLMAdapter(course_id)
        judge = quiz_semantic_judge_factory(course_id) if quiz_semantic_judge_factory else None

        quiz_id = await generate_quiz(
            course_id=course_id,
            created_by=user_id,
            topic_ids=topic_ids,
            mcq_count=mcq_count,
            fill_blank_count=fill_blank_count,
            difficulty=str(payload.get("difficulty", "medium")),
            language=str(payload.get("language", "en")),
            retriever=retriever,
            llm=llm,
            repository=repository,
            semantic_judge=judge,
            # A long quiz in one answer runs into the model's length limit and is lost, so it is made in small parts.
            split_mixed_batches=True,
            generation_batch_size=3,
            judge_batch_size=3,
            max_chunks_per_batch=4,
        )
        warnings = await _missing_questions(sf, quiz_id, mcq_count + fill_blank_count)
        return {"quiz_id": str(quiz_id), "warnings": warnings + await _uneven_options(sf, quiz_id)}

    async def _handle_rewrite_task(
        payload: dict[str, Any], sf: async_sessionmaker[AsyncSession]
    ) -> dict[str, Any]:
        from app.ai.assignments.pipeline import AssignmentLLMAdapter, rewrite_task

        assignment_id, index = UUID(str(payload["assignment_id"])), int(payload["task_number"]) - 1

        async def current(session: AsyncSession, lock: bool = False) -> Assignment:
            row = await session.get(Assignment, assignment_id, with_for_update=lock)
            if row is None:
                raise JobRefused("This assignment no longer exists.")
            if row.status != "draft":
                raise JobRefused("The assignment is published. Unpublish it to rewrite a task.")
            if index >= len(row.tasks or []):
                raise JobRefused("This task is no longer in the assignment.")
            return row

        async with sf() as session:
            row = await current(session)
            course_id, tasks = row.course_id, list(row.tasks)
            topic = tasks[index].get("topic_id") if isinstance(tasks[index], dict) else None
            known = set(await topic_scope(session, course_id, []))
            topic_ids = [UUID(topic)] if topic and UUID(topic) in known else sorted(known)

        llm = assignment_llm_factory(course_id) if assignment_llm_factory else AssignmentLLMAdapter(course_id)
        task = await rewrite_task(
            tasks=[task_text(t, n) for n, t in enumerate(tasks, start=1)],
            index=index,
            hint=payload.get("hint"),
            chunks=await _SessionTopicRetriever(sf).get_topic_chunks(course_id, topic_ids),
            llm=llm,
        )
        async with sf() as session:
            row = await current(session, lock=True)
            if row.tasks != tasks:
                raise JobRefused("You changed the tasks while the AI was writing. Your version was kept.")
            marks = tasks[index].get("max_marks") if isinstance(tasks[index], dict) else None
            new = {**task.model_dump(mode="json", exclude_none=True), **({"max_marks": marks} if marks else {})}
            row.tasks = [*tasks[:index], new, *tasks[index + 1 :]]
            await session.commit()
        return {"assignment_id": str(assignment_id), "task_number": index + 1}

    async def handle_assignment_generation(
        payload: dict[str, Any],
        created_by: UUID | None,
        job_id: UUID | None = None,
    ) -> dict[str, Any]:
        from app.ai.assignments.pipeline import AssignmentLLMAdapter, generate_assignment

        sf = _sf()
        if payload.get("assignment_id"):
            return await _handle_rewrite_task(payload, sf)

        user_id = _require_created_by(created_by, "assignment_generation")
        course_id = UUID(str(payload["course_id"]))
        topic_ids = [UUID(str(t)) for t in payload["topic_ids"]]

        retriever = _SessionTopicRetriever(sf)
        repository = SQLAssignmentRepository(sf)
        llm = (
            assignment_llm_factory(course_id)
            if assignment_llm_factory
            else AssignmentLLMAdapter(course_id)
        )

        assignment, assignment_id = await generate_assignment(
            course_id=course_id,
            created_by=user_id,
            topic_ids=topic_ids,
            task_count=int(payload.get("task_count", 1)),
            difficulty=str(payload.get("difficulty", "medium")),
            learning_objectives=list(payload.get("learning_objectives", ["Demonstrate understanding."])),
            language=str(payload.get("language", "en")),
            retriever=retriever,
            llm=llm,
            repository=repository,
        )
        return {"assignment_id": str(assignment_id) if assignment_id else None, "title": assignment.title}

    async def handle_grading(
        payload: dict[str, Any],
        created_by: UUID | None,
        job_id: UUID | None = None,
    ) -> dict[str, Any]:
        from app.ai.assignments.pipeline import (
            AssignmentLLMAdapter,
            SubmissionFlagged,
            evaluate_assignment_submission,
        )

        sf = _sf()
        assignment_id = UUID(str(payload["assignment_id"]))
        submission_id = UUID(str(payload["submission_id"]))

        async with sf() as session:
            assignment_row = await session.get(Assignment, assignment_id)
            if assignment_row is None:
                raise ValueError(f"Assignment {assignment_id} not found.")
            sub_row = await session.get(Submission, submission_id)
            if sub_row is None or sub_row.assignment_id != assignment_id:
                raise ValueError(f"Submission {submission_id} does not belong to assignment {assignment_id}.")
            if payload.get("course_id") and UUID(str(payload["course_id"])) != assignment_row.course_id:
                raise ValueError("Job course_id does not match assignment course_id.")

            criteria_rows = list(
                (
                    await session.execute(
                        select(AssignmentCriterion)
                        .where(AssignmentCriterion.assignment_id == assignment_id)
                        .order_by(AssignmentCriterion.position.asc())
                    )
                )
                .scalars()
                .all()
            )
            if not criteria_rows:
                raise ValueError(f"Assignment {assignment_id} has no marking criteria.")
            if payload.get("submission_text") and sub_row.text_answer not in (None, payload["submission_text"]):
                return {"feedback_id": None, "replaced": True}  # newer work has its own job

            course_id = assignment_row.course_id
            submission_text = str(payload.get("submission_text") or sub_row.text_answer or "")
            tasks = _grading_tasks(assignment_row.tasks, assignment_row.title, assignment_row.instructions)
            rubric = [
                RubricCriterion(
                    name=c.name,
                    description=c.description or c.name,
                    max_points=float(c.max_marks),
                )
                for c in criteria_rows
            ]
            assignment_schema = GeneratedAssignment(
                title=assignment_row.title,
                instructions=assignment_row.instructions,
                difficulty="medium",
                learning_objectives=["Evaluate submitted work against trainer rubric."],
                tasks=tasks,
                rubric=rubric,
            )

        llm = (
            assignment_llm_factory(course_id)
            if assignment_llm_factory
            else AssignmentLLMAdapter(course_id)
        )
        repository = SQLAssignmentRepository(sf, graded_text=sub_row.text_answer)

        try:
            evaluation, feedback_id = await evaluate_assignment_submission(
                course_id=course_id,
                assignment_id=assignment_id,
                submission_id=submission_id,
                assignment=assignment_schema,
                submission_text=submission_text,
                llm=llm,
                repository=repository,
            )
        except SubmissionFlagged:
            # Retrying cannot help. Tell the trainer why there is no AI suggestion.
            async with sf() as session:
                flagged = await session.get(Submission, submission_id)
                if flagged is not None:
                    flagged.ai_grade = {
                        "flagged": "prompt_injection",
                        "message": "This submission contains text aimed at the AI grader. Please mark it by hand.",
                    }
                    await session.commit()
            return {"feedback_id": None, "flagged": "prompt_injection"}
        return {
            "feedback_id": str(feedback_id) if feedback_id else None,
            "total_points": evaluation.total_points,
            "max_points": evaluation.max_points,
        }

    async def handle_evaluation(
        payload: dict[str, Any],
        created_by: UUID | None,
        job_id: UUID | None = None,
    ) -> dict[str, Any]:
        from app.ai.evaluation.judge import average_scores, score_answer
        from app.ai.llm import embed as default_embed
        from app.ai.retrieval import HybridRetriever, HybridTutorRetrieverAdapter
        from app.ai.retrieval.adapters import LLMModuleEmbeddingAdapter
        from app.ai.tutor import make_grounding_checker, make_llm, run_tutor

        sf = _sf()
        course_id = UUID(str(payload["course_id"]))
        embed_callable = embedding_fn or default_embed
        # "scores": also let the judge model give the four RAGAS scores (one more AI call per question).
        # "max_cases": only the first questions, for slow local models.
        config = payload.get("config") or {}
        per_case_scores: list[dict[str, float | None]] = []

        async with sf() as session:
            run_row: EvaluationRun | None = None
            if payload.get("evaluation_run_id"):
                run_row = await session.get(EvaluationRun, UUID(str(payload["evaluation_run_id"])))
            elif job_id is not None:
                run_row = (
                    await session.execute(
                        select(EvaluationRun).where(EvaluationRun.job_id == job_id)
                    )
                ).scalar_one_or_none()

            if run_row is not None:
                run_row.status = "running"
                await session.commit()
                run_id = run_row.id
            else:
                run_id = None

            cases = list(
                (
                    await session.execute(
                        select(EvalCase)
                        .where(EvalCase.course_id == course_id)
                        .order_by(EvalCase.created_at.asc())
                        .limit(config.get("max_cases"))
                    )
                )
                .scalars()
                .all()
            )

        if not cases:
            if run_id is not None:
                async with sf() as session:
                    run_row = await session.get(EvaluationRun, run_id)
                    if run_row is not None:
                        run_row.status = "completed"
                        run_row.metrics = {"total_cases": 0, "grounded_rate": 0.0, "refusal_rate": 0.0}
                        run_row.finished_at = datetime.now(UTC)
                        await session.commit()
            return {"evaluation_run_id": str(run_id) if run_id else None, "total_cases": 0}

        llm = tutor_llm_factory(str(course_id)) if tutor_llm_factory else make_llm(str(course_id), caller="evaluation")
        grounding = (
            grounding_checker_factory(str(course_id))
            if grounding_checker_factory
            else make_grounding_checker(str(course_id), caller="tutor_grounding")
        )

        grounded_count = 0
        refused_count = 0
        error_count = 0

        for case in cases:
            answer: str | None = None
            contexts: list[str] = []
            case_metrics: dict[str, Any] = {}
            err_msg: str | None = None
            try:
                hybrid = HybridRetriever(
                    _SessionChunkRepository(sf),
                    LLMModuleEmbeddingAdapter(embed_callable, caller="retrieval"),
                )
                tutor_retriever = HybridTutorRetrieverAdapter(hybrid)
                tutor_res = await run_tutor(
                    course_id=str(course_id),
                    question=case.question,
                    retriever=tutor_retriever,
                    llm=llm,
                    grounding_checker=grounding,
                    require_grounding=True,
                )
                answer = tutor_res.answer
                contexts = list(tutor_res.contexts)
                case_metrics = {
                    "grounding_ok": tutor_res.grounding_ok,
                    "refused": tutor_res.refused,
                    "citation_count": len(tutor_res.citations),
                    "guardrail_flags": list(tutor_res.guardrail_flags),
                }
                if tutor_res.grounding_ok:
                    grounded_count += 1
                if tutor_res.refused:
                    refused_count += 1
                elif config.get("scores") and contexts:
                    try:
                        scores = await score_answer(
                            question=case.question,
                            answer=tutor_res.answer,
                            contexts=contexts,
                            reference=case.reference_answer,
                            course_id=str(course_id),
                        )
                        case_metrics |= scores
                        per_case_scores.append(scores)
                    except Exception as exc:  # the answer itself still counts
                        logger.warning("evaluation_scores_failed error_type=%s", type(exc).__name__)
            except Exception as exc:
                error_count += 1
                err_msg = f"Evaluation case failed ({type(exc).__name__})."

            if run_id is not None:
                async with sf() as session:
                    await save_evaluation_result(
                        session,
                        run_id=run_id,
                        case_id=case.id,
                        answer=answer,
                        contexts=contexts or None,
                        metrics=case_metrics or None,
                        error=err_msg,
                    )
                    await session.commit()

        summary = {
            "total_cases": len(cases),
            "grounded_rate": round(grounded_count / len(cases), 4),
            "refusal_rate": round(refused_count / len(cases), 4),
            "error_count": error_count,
        }
        if config.get("scores"):
            summary |= {**average_scores(per_case_scores), "scored_cases": len(per_case_scores)}
        if run_id is not None:
            async with sf() as session:
                run_row = await session.get(EvaluationRun, run_id)
                if run_row is not None:
                    run_row.status = "completed" if error_count < len(cases) else "failed"
                    run_row.metrics = summary
                    run_row.finished_at = datetime.now(UTC)
                    await session.commit()

        return {"evaluation_run_id": str(run_id) if run_id else None, **summary}

    return {
        "ingest": handle_ingest,
        "quiz_generation": handle_quiz_generation,
        "assignment_generation": handle_assignment_generation,
        "grading": handle_grading,
        "evaluation": handle_evaluation,
    }


async def dispatch_job(
    *,
    job_type: str,
    payload: dict[str, Any],
    created_by: UUID | None = None,
    job_id: UUID | None = None,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
    handlers: dict[str, JobHandler] | None = None,
) -> dict[str, Any]:
    handler_map = (
        handlers if handlers is not None else build_default_handlers(session_factory=session_factory)
    )
    if job_type not in handler_map:
        raise ValueError(
            f"Unknown job type {job_type!r}. Expected one of: {list(_REQUIRED_JOB_TYPES)}"
        )
    return await handler_map[job_type](payload, created_by, job_id)
