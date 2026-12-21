import asyncio
import logging
import socket
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.assignment import Assignment, AssignmentCriterion, Submission, SubmissionScore
from app.models.document import Document
from app.models.evaluation import EvalCase, EvaluationResult, EvaluationRun
from app.models.job import AIJob
from app.models.quiz import Question, Quiz
from app.models.reference import DocumentChunk, Topic
from app.services.ai_provider import (
    evaluate_case_with_ai,
    generate_assignment_draft,
    generate_quiz_questions,
    grade_submission_with_ai,
)
from app.services.job_service import (
    claim_next_job,
    mark_job_failed_or_retry,
    mark_job_succeeded,
    requeue_stuck_jobs,
)
from app.services.usage_service import record_usage_event
from app.workers.document_worker import process_document as process_uploaded_document


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def _handle_ingest_job(db: AsyncSession, job: AIJob) -> dict:
    raw_doc_id = job.payload.get("document_id")
    if not raw_doc_id:
        raise ValueError("ingest job payload is missing document_id.")

    doc_id = uuid.UUID(str(raw_doc_id))
    result = await db.execute(select(Document).where(Document.id == doc_id))
    document = result.scalar_one_or_none()
    if document is None:
        raise ValueError(f"Document not found: {doc_id}")

    processed = await process_uploaded_document(
        {
            "id": document.id,
            "storage_path": document.storage_path,
            "mime_type": document.mime_type,
            "filename": document.filename,
        }
    )
    if processed is None:
        raise RuntimeError(f"Document ingestion failed for {doc_id}")

    return {
        "document_id": str(doc_id),
        "chunk_count": processed["chunk_count"],
        "page_count": processed["page_count"],
        "status": "ready",
    }


async def _load_course_context(
    db: AsyncSession,
    course_id: uuid.UUID,
    topic_ids: list[uuid.UUID],
) -> tuple[list[str], list[dict]]:
    if topic_ids:
        topic_result = await db.execute(
            select(Topic).where(Topic.course_id == course_id, Topic.id.in_(topic_ids))
        )
    else:
        topic_result = await db.execute(
            select(Topic).where(Topic.course_id == course_id).order_by(Topic.position.asc())
        )
    topic_titles = [t.title for t in topic_result.scalars().all()]

    chunk_result = await db.execute(
        select(DocumentChunk)
        .where(DocumentChunk.course_id == course_id)
        .order_by(DocumentChunk.chunk_index.asc())
        .limit(20)
    )
    chunks = [
        {"id": c.id, "content": c.content, "heading": c.heading}
        for c in chunk_result.scalars().all()
    ]
    return topic_titles, chunks


async def _handle_quiz_generation_job(db: AsyncSession, job: AIJob) -> dict:
    payload = job.payload
    course_id_raw = payload.get("course_id") or job.course_id
    if not course_id_raw:
        raise ValueError("quiz_generation payload is missing course_id.")
    course_id = uuid.UUID(str(course_id_raw))

    raw_topics = payload.get("topics") or []
    topic_ids = [uuid.UUID(str(t)) for t in raw_topics]
    topic_titles, chunks = await _load_course_context(db, course_id, topic_ids)

    # Single-question regeneration mode
    if payload.get("mode") == "regenerate_question":
        question_id = uuid.UUID(str(payload["question_id"]))
        q_result = await db.execute(select(Question).where(Question.id == question_id))
        question = q_result.scalar_one_or_none()
        if question is None:
            raise ValueError(f"Question not found: {question_id}")

        mcq_count = 1 if question.type == "mcq" else 0
        fill_count = 1 if question.type == "fill_blank" else 0
        generated = generate_quiz_questions(
            mcq_count=mcq_count,
            fill_blank_count=fill_count,
            difficulty=question.difficulty,
            topic_titles=topic_titles,
            chunks=chunks,
        )
        new_q = generated["questions"][0]
        hint = payload.get("hint")
        question.text = f"{new_q['text']} (hint: {hint})" if hint else new_q["text"]
        question.options = new_q["options"]
        question.correct_index = new_q["correct_index"]
        question.accepted_answers = new_q["accepted_answers"]
        question.explanation = new_q["explanation"]

        await record_usage_event(
            db=db,
            kind="quiz_generation",
            model=generated["model"],
            input_tokens=generated["input_tokens"],
            output_tokens=generated["output_tokens"],
            cost_usd=generated["cost_usd"],
            latency_ms=generated["latency_ms"],
            user_id=job.created_by,
            course_id=course_id,
            job_id=job.id,
        )
        await db.commit()
        return {"question_id": str(question.id), "quiz_id": str(question.quiz_id)}

    # Full draft quiz generation mode
    mcq_count = int(payload.get("mcq_count", 4))
    fill_blank_count = int(payload.get("fill_blank_count", 1))
    difficulty = payload.get("difficulty", "medium")
    title = payload.get("title") or "Generated Draft Quiz"

    generated = generate_quiz_questions(
        mcq_count=mcq_count,
        fill_blank_count=fill_blank_count,
        difficulty=difficulty,
        topic_titles=topic_titles,
        chunks=chunks,
    )

    quiz = Quiz(
        course_id=course_id,
        title=title,
        description="Auto-generated draft quiz.",
        difficulty=difficulty,
        status="draft",
        created_by=job.created_by,
    )
    db.add(quiz)
    await db.flush()

    for q_data in generated["questions"]:
        question = Question(
            quiz_id=quiz.id,
            course_id=course_id,
            topic_id=topic_ids[0] if topic_ids else None,
            position=q_data["position"],
            type=q_data["type"],
            text=q_data["text"],
            options=q_data["options"],
            correct_index=q_data["correct_index"],
            accepted_answers=q_data["accepted_answers"],
            explanation=q_data["explanation"],
            difficulty=q_data["difficulty"],
            points=q_data["points"],
        )
        db.add(question)

    await record_usage_event(
        db=db,
        kind="quiz_generation",
        model=generated["model"],
        input_tokens=generated["input_tokens"],
        output_tokens=generated["output_tokens"],
        cost_usd=generated["cost_usd"],
        latency_ms=generated["latency_ms"],
        user_id=job.created_by,
        course_id=course_id,
        job_id=job.id,
    )
    await db.commit()
    return {"quiz_id": str(quiz.id), "question_count": len(generated["questions"])}


async def _handle_assignment_generation_job(db: AsyncSession, job: AIJob) -> dict:
    payload = job.payload
    course_id_raw = payload.get("course_id") or job.course_id
    if not course_id_raw:
        raise ValueError("assignment_generation payload is missing course_id.")
    course_id = uuid.UUID(str(course_id_raw))

    topic_ids = [uuid.UUID(str(t)) for t in (payload.get("topics") or [])]
    topic_titles, _chunks = await _load_course_context(db, course_id, topic_ids)

    task_count = int(payload.get("task_count", 3))
    title = payload.get("title") or "Generated Draft Assignment"

    draft = generate_assignment_draft(
        title=title,
        task_count=task_count,
        topic_titles=topic_titles,
    )

    assignment = Assignment(
        course_id=course_id,
        title=draft["title"],
        instructions=draft["instructions"],
        tasks=draft["tasks"],
        model_answer=draft["model_answer"],
        status="draft",
        created_by=job.created_by,
    )
    db.add(assignment)
    await db.flush()

    for item in draft["criteria"]:
        db.add(
            AssignmentCriterion(
                assignment_id=assignment.id,
                position=item["position"],
                name=item["name"],
                description=item["description"],
                max_marks=item["max_marks"],
            )
        )

    await record_usage_event(
        db=db,
        kind="assignment_generation",
        model=draft["model"],
        input_tokens=draft["input_tokens"],
        output_tokens=draft["output_tokens"],
        cost_usd=draft["cost_usd"],
        latency_ms=draft["latency_ms"],
        user_id=job.created_by,
        course_id=course_id,
        job_id=job.id,
    )
    await db.commit()
    return {"assignment_id": str(assignment.id)}


async def _handle_grading_job(db: AsyncSession, job: AIJob) -> dict:
    raw_sub_id = job.payload.get("submission_id")
    if not raw_sub_id:
        raise ValueError("grading payload is missing submission_id.")
    submission_id = uuid.UUID(str(raw_sub_id))

    sub_result = await db.execute(select(Submission).where(Submission.id == submission_id))
    submission = sub_result.scalar_one_or_none()
    if submission is None:
        raise ValueError(f"Submission not found: {submission_id}")

    a_result = await db.execute(select(Assignment).where(Assignment.id == submission.assignment_id))
    assignment = a_result.scalar_one_or_none()
    if assignment is None:
        raise ValueError(f"Assignment not found: {submission.assignment_id}")

    c_result = await db.execute(
        select(AssignmentCriterion)
        .where(AssignmentCriterion.assignment_id == assignment.id)
        .order_by(AssignmentCriterion.position.asc())
    )
    criteria = [
        {"id": c.id, "name": c.name, "max_marks": c.max_marks}
        for c in c_result.scalars().all()
    ]

    graded = grade_submission_with_ai(
        text_answer=submission.text_answer or "",
        criteria=criteria,
        model_answer=assignment.model_answer,
    )

    for score_item in graded["criterion_scores"]:
        existing_res = await db.execute(
            select(SubmissionScore).where(
                SubmissionScore.submission_id == submission.id,
                SubmissionScore.criterion_id == score_item["criterion_id"],
            )
        )
        score_row = existing_res.scalar_one_or_none()
        if score_row is None:
            db.add(
                SubmissionScore(
                    submission_id=submission.id,
                    assignment_id=assignment.id,
                    criterion_id=score_item["criterion_id"],
                    ai_score=score_item["ai_score"],
                    ai_justification=score_item["ai_justification"],
                )
            )
        else:
            score_row.ai_score = score_item["ai_score"]
            score_row.ai_justification = score_item["ai_justification"]

    submission.ai_grade = graded["ai_grade"]
    # Do not overwrite a trainer's final grade
    if submission.status == "submitted":
        submission.status = "ai_graded"

    await record_usage_event(
        db=db,
        kind="grading",
        model=graded["model"],
        input_tokens=graded["input_tokens"],
        output_tokens=graded["output_tokens"],
        cost_usd=graded["cost_usd"],
        latency_ms=graded["latency_ms"],
        user_id=submission.user_id,
        course_id=assignment.course_id,
        job_id=job.id,
    )
    await db.commit()
    return {
        "submission_id": str(submission.id),
        "ai_grade": graded["ai_grade"],
    }


async def _handle_evaluation_job(db: AsyncSession, job: AIJob) -> dict:
    raw_run_id = job.payload.get("evaluation_run_id")
    if not raw_run_id:
        raise ValueError("evaluation payload is missing evaluation_run_id.")
    run_id = uuid.UUID(str(raw_run_id))

    run_result = await db.execute(select(EvaluationRun).where(EvaluationRun.id == run_id))
    eval_run = run_result.scalar_one_or_none()
    if eval_run is None:
        raise ValueError(f"EvaluationRun not found: {run_id}")

    eval_run.status = "running"
    await db.commit()

    course_id = eval_run.course_id
    cases_query = select(EvalCase)
    if course_id is not None:
        cases_query = cases_query.where(EvalCase.course_id == course_id)
    cases = list((await db.execute(cases_query)).scalars().all())

    chunks = []
    if course_id is not None:
        _titles, chunks = await _load_course_context(db, course_id, [])

    totals = {
        "faithfulness": 0.0,
        "answer_relevancy": 0.0,
        "context_precision": 0.0,
        "context_recall": 0.0,
    }
    total_input = 0
    total_output = 0
    total_latency = 0

    for case in cases:
        outcome = evaluate_case_with_ai(
            question=case.question,
            reference_answer=case.reference_answer,
            reference_context=case.reference_context,
            chunks=chunks,
        )
        total_input += outcome["input_tokens"]
        total_output += outcome["output_tokens"]
        total_latency += outcome["latency_ms"]

        for key in totals:
            totals[key] += float(outcome["metrics"].get(key, 0.0))

        existing = (
            await db.execute(
                select(EvaluationResult).where(
                    EvaluationResult.run_id == eval_run.id,
                    EvaluationResult.case_id == case.id,
                )
            )
        ).scalar_one_or_none()

        if existing is None:
            db.add(
                EvaluationResult(
                    run_id=eval_run.id,
                    case_id=case.id,
                    answer=outcome["answer"],
                    contexts=outcome["contexts"],
                    metrics=outcome["metrics"],
                )
            )
        else:
            existing.answer = outcome["answer"]
            existing.contexts = outcome["contexts"]
            existing.metrics = outcome["metrics"]
            existing.error = None

    count = len(cases)
    avg_metrics = {
        key: round(value / count, 4) if count > 0 else 0.0
        for key, value in totals.items()
    }
    eval_run.status = "completed"
    eval_run.metrics = avg_metrics
    eval_run.finished_at = datetime.now(timezone.utc)

    await record_usage_event(
        db=db,
        kind="evaluation",
        model="stub-local-v1",
        input_tokens=total_input,
        output_tokens=total_output,
        cost_usd=0,
        latency_ms=total_latency,
        user_id=job.created_by,
        course_id=course_id,
        job_id=job.id,
    )
    await db.commit()
    return {
        "evaluation_run_id": str(eval_run.id),
        "case_count": count,
        "metrics": avg_metrics,
    }


JOB_HANDLERS = {
    "ingest": _handle_ingest_job,
    "quiz_generation": _handle_quiz_generation_job,
    "assignment_generation": _handle_assignment_generation_job,
    "grading": _handle_grading_job,
    "evaluation": _handle_evaluation_job,
}


async def execute_job(job: AIJob) -> dict | None:
    """Execute one claimed job with timeout and automatic retry/failure tracking."""
    handler = JOB_HANDLERS.get(job.type)
    if handler is None:
        async with SessionLocal() as db:
            await mark_job_failed_or_retry(db, job.id, f"Unknown job type: {job.type}")
        return None

    try:
        async with SessionLocal() as db:
            result = await asyncio.wait_for(
                handler(db, job),
                timeout=settings.JOB_EXECUTION_TIMEOUT_SECONDS,
            )

        async with SessionLocal() as db:
            await mark_job_succeeded(db, job.id, result)

        logger.info("Job succeeded: %s (%s)", job.id, job.type)
        return result

    except asyncio.TimeoutError:
        async with SessionLocal() as db:
            await mark_job_failed_or_retry(db, job.id, "Job execution timed out.")
        return None

    except Exception as error:
        logger.exception("Job failed: %s (%s)", job.id, job.type)
        # If this was an evaluation job and it won't retry, mark evaluation_run failed too
        async with SessionLocal() as db:
            updated_job = await mark_job_failed_or_retry(db, job.id, str(error))
            if updated_job.type == "evaluation" and updated_job.status == "failed":
                raw_run_id = job.payload.get("evaluation_run_id")
                if raw_run_id:
                    run_res = await db.execute(
                        select(EvaluationRun).where(
                            EvaluationRun.id == uuid.UUID(str(raw_run_id))
                        )
                    )
                    eval_run = run_res.scalar_one_or_none()
                    if eval_run is not None:
                        eval_run.status = "failed"
                        eval_run.finished_at = datetime.now(timezone.utc)
                        await db.commit()
        return None


async def run_job_worker_once(worker_id: str | None = None) -> bool:
    """Recover stuck jobs and run a single queued job if available."""
    effective_worker_id = worker_id or f"{socket.gethostname()}-{uuid.uuid4().hex[:8]}"

    async with SessionLocal() as db:
        recovered = await requeue_stuck_jobs(db)
        if recovered:
            logger.warning("Re-queued/failed %s stuck job(s).", recovered)

    async with SessionLocal() as db:
        job = await claim_next_job(db, effective_worker_id)

    if job is None:
        return False

    await execute_job(job)
    return True


async def run_worker():
    """Continuously poll ai_jobs and execute queued jobs."""
    worker_id = f"{socket.gethostname()}-{uuid.uuid4().hex[:8]}"
    logger.info("AI job worker started (worker_id=%s).", worker_id)

    while True:
        try:
            did_work = await run_job_worker_once(worker_id)
            if not did_work:
                await asyncio.sleep(settings.WORKER_POLL_INTERVAL_SECONDS)
        except Exception:
            logger.exception("Unexpected error in AI job worker loop.")
            await asyncio.sleep(settings.WORKER_POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    asyncio.run(run_worker())
