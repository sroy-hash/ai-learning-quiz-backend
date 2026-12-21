"""Unified ``ai_jobs`` dispatcher mapping all 5 job types to ``app.ai`` entry points."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

JobHandler = Callable[[dict[str, Any], UUID | None], Awaitable[dict[str, Any]]]

_REQUIRED_JOB_TYPES = (
    "ingest",
    "quiz_generation",
    "assignment_generation",
    "grading",
    "evaluation",
)


def build_default_handlers(session_factory=None) -> dict[str, JobHandler]:
    """Build the canonical handler map for all 5 ``01_schema.sql`` job types.

    Each handler delegates directly to the shared ``app.ai`` module rather than
    re-implementing parsing, retrieval, generation, grading, or evaluation.
    """

    async def handle_ingest(payload: dict[str, Any], created_by: UUID | None) -> dict[str, Any]:
        from app.ai.ingestion.pipeline import ingest_document
        from app.ai.llm.config import settings as ai_settings

        document_id = str(payload["document_id"])
        doc_repo = payload.get("_doc_repo")
        chunk_repo = payload.get("_chunk_repo")
        if doc_repo is None or chunk_repo is None:
            raise RuntimeError("Real document/chunk repository adapter must be injected by worker runtime.")
        result = await ingest_document(
            document_id,
            doc_repo=doc_repo,
            chunk_repo=chunk_repo,
            chunk_tokens=ai_settings.chunk_tokens,
            chunk_overlap=ai_settings.chunk_overlap,
        )
        return result.model_dump(mode="json")

    async def handle_quiz_generation(payload: dict[str, Any], created_by: UUID | None) -> dict[str, Any]:
        from app.ai.quiz.llm_adapter import QuizLLMAdapter
        from app.ai.quiz.pipeline import generate_quiz

        course_id = UUID(str(payload["course_id"]))
        topic_ids = [UUID(str(t)) for t in payload["topic_ids"]]
        retriever = payload.get("_retriever")
        repository = payload.get("_repository")
        llm = payload.get("_llm") or QuizLLMAdapter(course_id)
        if retriever is None or repository is None:
            raise RuntimeError("Quiz retriever/repository adapters must be injected by worker runtime.")
        quiz_id = await generate_quiz(
            org_id=course_id,
            course_id=course_id,
            created_by=created_by or course_id,
            topic_ids=topic_ids,
            mcq_count=int(payload.get("mcq_count", 0)),
            fill_blank_count=int(payload.get("fill_blank_count", 0)),
            difficulty=str(payload.get("difficulty", "medium")),
            language=str(payload.get("language", "en")),
            retriever=retriever,
            llm=llm,
            repository=repository,
        )
        return {"quiz_id": str(quiz_id)}

    async def handle_assignment_generation(payload: dict[str, Any], created_by: UUID | None) -> dict[str, Any]:
        from app.ai.assignments.pipeline import AssignmentLLMAdapter, generate_assignment

        course_id = UUID(str(payload["course_id"]))
        topic_ids = [UUID(str(t)) for t in payload["topic_ids"]]
        retriever = payload.get("_retriever")
        repository = payload.get("_repository")
        llm = payload.get("_llm") or AssignmentLLMAdapter(course_id)
        if retriever is None:
            raise RuntimeError("Topic retriever adapter must be injected by worker runtime.")
        assignment, assignment_id = await generate_assignment(
            org_id=course_id,
            course_id=course_id,
            created_by=created_by or course_id,
            topic_ids=topic_ids,
            task_count=int(payload.get("task_count", 1)),
            difficulty=str(payload.get("difficulty", "medium")),
            learning_objectives=list(payload.get("learning_objectives", ["Demonstrate understanding."])),
            retriever=retriever,
            llm=llm,
            repository=repository,
        )
        return {"assignment_id": str(assignment_id) if assignment_id else None, "title": assignment.title}

    async def handle_grading(payload: dict[str, Any], created_by: UUID | None) -> dict[str, Any]:
        from app.ai.assignments.pipeline import AssignmentLLMAdapter, evaluate_assignment_submission

        course_id = UUID(str(payload["course_id"]))
        llm = payload.get("_llm") or AssignmentLLMAdapter(course_id)
        evaluation, feedback_id = await evaluate_assignment_submission(
            org_id=course_id,
            course_id=course_id,
            assignment_id=UUID(str(payload["assignment_id"])),
            submission_id=UUID(str(payload["submission_id"])),
            assignment=payload["_assignment"],
            submission_text=str(payload["submission_text"]),
            llm=llm,
            repository=payload.get("_repository"),
        )
        return {
            "feedback_id": str(feedback_id) if feedback_id else None,
            "total_points": evaluation.total_points,
            "max_points": evaluation.max_points,
        }

    async def handle_evaluation(payload: dict[str, Any], created_by: UUID | None) -> dict[str, Any]:
        from app.ai.evaluation.ragas_runner import run_ragas_evaluation

        out = await run_ragas_evaluation(
            payload.get("_cases", []),
            tutor_runner=payload["_tutor_runner"],
            config=payload.get("config"),
            ragas_evaluator=payload.get("_ragas_evaluator"),
        )
        return out.model_dump(mode="json")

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
    handlers: dict[str, JobHandler] | None = None,
) -> dict[str, Any]:
    handler_map = handlers if handlers is not None else build_default_handlers()
    if job_type not in handler_map:
        raise ValueError(
            f"Unknown job type {job_type!r}. Expected one of: {list(_REQUIRED_JOB_TYPES)}"
        )
    return await handler_map[job_type](payload, created_by)
