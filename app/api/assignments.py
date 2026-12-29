"""Assignments & rubric grading endpoints (``/api/v1``)."""

import asyncio
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.assignments.schemas import task_text
from app.ai.ingestion.parsing import ParsingError, parse_document
from app.core.database import get_session
from app.core.dependencies import CurrentUser, get_current_user, require_role
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.core.rate_limit import rate_limit
from app.models.assignments import Assignment, Submission
from app.repositories import assignments as repo
from app.repositories import jobs as job_repo
from app.repositories.courses import paginate
from app.schemas.common import Page, PageParams, pagination
from app.services import storage
from app.services.courses import require_course, topic_scope

router = APIRouter(prefix="", tags=["assignments"])
router.dependencies.append(Depends(rate_limit()))
ai_limit = Depends(rate_limit("ai"))
MAX_ANSWER_CHARS = 10_000


class AssignmentGenerateRequest(BaseModel):
    topic_ids: list[UUID] = Field([], max_length=50)  # none: all material of the course
    task_count: int = Field(default=1, ge=1, le=10)
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")
    learning_objectives: list[str] = Field(min_length=1)


class CriterionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(None, max_length=2000)
    max_marks: Decimal = Field(gt=0, le=1000, decimal_places=2)


class TaskInput(BaseModel):
    """``topic_id`` and ``source_chunk_ids`` name the material of an AI-written task; send them back unchanged."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    prompt: str = Field(min_length=1, max_length=10000)
    expected_solution_points: list[str] = Field([], max_length=30)
    max_marks: float | None = Field(None, gt=0, le=1000)
    topic_id: UUID | None = None
    source_chunk_ids: list[UUID] = Field([], max_length=50)


def _different_names(value: list[CriterionInput]) -> list[CriterionInput]:
    if len({c.name.casefold() for c in value}) != len(value):
        raise ValueError("Criterion names must be different")
    return value


class AssignmentCreate(BaseModel):
    """An assignment written by hand. It starts as a draft."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    instructions: str = Field(min_length=1, max_length=20000)
    model_answer: str | None = Field(None, max_length=20000)
    due_at: AwareDatetime | None = None
    tasks: list[TaskInput] = Field([], max_length=20)
    criteria: list[CriterionInput] = Field(min_length=1, max_length=20)

    names_differ = field_validator("criteria")(_different_names)


class AssignmentUpdate(BaseModel):
    """Only the fields that are sent change. ``due_at: null`` removes the due date."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field("", min_length=1, max_length=200)
    instructions: str = Field("", min_length=1, max_length=20000)
    model_answer: str | None = Field(None, max_length=20000)
    due_at: AwareDatetime | None = None
    tasks: list[TaskInput] = Field([], max_length=20)
    criteria: list[CriterionInput] = Field([], min_length=1, max_length=20)

    names_differ = field_validator("criteria")(_different_names)


class TaskRewriteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    hint: str | None = Field(None, max_length=500)


class SubmissionCreate(BaseModel):
    text_answer: str = Field(min_length=1, max_length=MAX_ANSWER_CHARS)


class CriterionGradeInput(BaseModel):
    criterion_id: UUID
    final_score: float = Field(ge=0)
    comment: str | None = None


class GradeSubmissionRequest(BaseModel):
    scores: list[CriterionGradeInput] = Field(min_length=1, max_length=20)
    feedback: str | None = None
    # The version that was read. Work can be replaced until it is graded, so marks for an older text are refused.
    submitted_at: AwareDatetime | None = None

    @field_validator("scores")
    @classmethod
    def one_score_per_criterion(cls, value: list[CriterionGradeInput]) -> list[CriterionGradeInput]:
        if len({s.criterion_id for s in value}) != len(value):
            raise ValueError("Each criterion can be scored only once")
        return value


async def _own_assignment(session: AsyncSession, user: CurrentUser, assignment_id: UUID) -> Assignment:
    """The assignment, locked for a change, if this user may manage its course."""
    assignment = await repo.get_assignment(session, assignment_id, lock=True)
    if assignment is None:
        raise NotFound("Assignment not found")
    await require_course(session, user, assignment.course_id)
    return assignment


@router.post("/courses/{course_id}/assignments/generate", status_code=status.HTTP_202_ACCEPTED, dependencies=[ai_limit])
async def enqueue_assignment_generation(
    course_id: UUID,
    body: AssignmentGenerateRequest,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await require_course(session, user, course_id)
    topic_ids = await topic_scope(session, course_id, body.topic_ids)
    job = await job_repo.enqueue_job(
        session,
        job_type="assignment_generation",
        course_id=course_id,
        created_by=user.user_id,
        payload={
            "course_id": str(course_id),
            "topic_ids": [str(t) for t in topic_ids],
            "task_count": body.task_count,
            "difficulty": body.difficulty,
            "learning_objectives": body.learning_objectives,
        },
    )
    await session.commit()
    return {"job_id": str(job.id), "status": job.status}


@router.post("/courses/{course_id}/assignments", status_code=status.HTTP_201_CREATED)
async def create_assignment(
    course_id: UUID,
    body: AssignmentCreate,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await require_course(session, user, course_id)
    values = body.model_dump()
    values["tasks"] = _stored_tasks(body.tasks)
    assignment = await repo.create_assignment(session, course_id=course_id, created_by=user.user_id, **values)
    await session.commit()
    return await get_assignment(assignment.id, user, session)


def _stored_tasks(tasks: list[TaskInput]) -> list[dict]:
    return [t.model_dump(mode="json", exclude_none=True) for t in tasks]


@router.get("/courses/{course_id}/assignments")
async def list_assignments(
    course_id: UUID,
    assignment_status: Literal["draft", "published", "archived"] | None = Query(None, alias="status"),
    p: PageParams = Depends(pagination),
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Page[dict]:
    """Learners always get published assignments only, whatever ``status`` they ask for."""
    await require_course(session, user, course_id)
    query = repo.assignments_query(course_id, assignment_status if user.is_staff else "published")
    rows, total = await paginate(session, query, p.offset, p.page_size)
    items = [
        {
            "id": str(a.id),
            "course_id": str(a.course_id),
            "title": a.title,
            "status": a.status,
            "due_at": a.due_at.isoformat() if a.due_at else None,
        }
        for a in rows
    ]
    return Page(items=items, total=total, page=p.page, page_size=p.page_size)


def _task_view(raw: Any, position: int, is_staff: bool) -> dict:
    """The tasks also hold the expected solution, which only staff may see."""
    title, prompt = task_text(raw, position)
    extra = raw if is_staff and isinstance(raw, dict) else {}
    return {**extra, "title": title, "prompt": prompt}


@router.get("/assignments/{assignment_id}")
async def get_assignment(
    assignment_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment = await repo.get_assignment(session, assignment_id)
    if assignment is None:
        raise NotFound("Assignment not found")
    await require_course(session, user, assignment.course_id)
    if assignment.status != "published" and not user.is_staff:
        raise Forbidden("Assignment is not published")
    data: dict = {
        "id": str(assignment.id),
        "course_id": str(assignment.course_id),
        "title": assignment.title,
        "instructions": assignment.instructions,
        "tasks": [_task_view(t, i, user.is_staff) for i, t in enumerate(assignment.tasks or [], start=1)],
        "status": assignment.status,
        "due_at": assignment.due_at.isoformat() if assignment.due_at else None,
    }
    # Never expose private marking criteria/model answers to learners.
    if user.is_staff:
        criteria = await repo.list_criteria(session, assignment_id)
        data["model_answer"] = assignment.model_answer
        data["criteria"] = [
            {
                "id": str(c.id),
                "position": c.position,
                "name": c.name,
                "description": c.description,
                "max_marks": float(c.max_marks),
            }
            for c in criteria
        ]
    return data


@router.post("/assignments/{assignment_id}/publish")
async def publish_assignment(
    assignment_id: UUID,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment = await _own_assignment(session, user, assignment_id)
    if assignment.status != "published":
        problems = []
        if not assignment.instructions.strip():
            problems.append("Write the instructions.")
        if not await repo.list_criteria(session, assignment_id):
            problems.append("Add at least one marking criterion.")
        for number, raw in enumerate(assignment.tasks or [], start=1):
            if not task_text(raw, number)[1].strip():
                problems.append(f"Task {number} has no text.")
        if assignment.due_at and assignment.due_at <= datetime.now(UTC):
            problems.append("The due date has already passed. Choose a later one or remove it.")
        if problems:
            raise Conflict(" ".join(problems))
    assignment.status = "published"
    await session.commit()
    return {"id": str(assignment.id), "status": assignment.status}


@router.put("/assignments/{assignment_id}")
@router.patch("/assignments/{assignment_id}")
async def update_assignment(
    assignment_id: UUID,
    body: AssignmentUpdate,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """The due date can change at any time; everything else only while the assignment is a draft."""
    assignment = await _own_assignment(session, user, assignment_id)
    changes = body.model_dump(exclude_unset=True)
    if set(changes) - {"due_at"} and assignment.status != "draft":
        raise Conflict("Only the due date of a published assignment can change; unpublish it first")
    if "tasks" in changes:
        changes["tasks"] = _stored_tasks(body.tasks)
    criteria = changes.pop("criteria", None)
    if criteria is not None:
        await repo.replace_criteria(session, assignment_id, criteria)
    for key, value in changes.items():
        setattr(assignment, key, value)
    await session.commit()
    return await get_assignment(assignment_id, user, session)


@router.post(
    "/assignments/{assignment_id}/tasks/{number}/regenerate",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[ai_limit],
)
async def regenerate_task(
    assignment_id: UUID,
    number: int,
    body: TaskRewriteRequest | None = None,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """The AI writes one task of a draft again. ``number`` counts from 1."""
    assignment = await _own_assignment(session, user, assignment_id)
    if assignment.status != "draft":
        raise Conflict("Only a draft can be edited; unpublish it first")
    if not 1 <= number <= len(assignment.tasks or []):
        raise NotFound("Task not found")
    job = await job_repo.enqueue_job(
        session,
        job_type="assignment_generation",
        course_id=assignment.course_id,
        created_by=user.user_id,
        payload={"assignment_id": str(assignment_id), "task_number": number, "hint": body.hint if body else None},
    )
    await session.commit()
    return {"job_id": str(job.id), "status": job.status}


@router.post("/assignments/{assignment_id}/unpublish")
async def unpublish_assignment(
    assignment_id: UUID,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment = await _own_assignment(session, user, assignment_id)
    if assignment.status != "published":
        raise Conflict("Assignment is not published")
    if await repo.has_submissions(session, assignment_id):
        raise Conflict("Learners have already submitted this assignment")
    assignment.status = "draft"
    await session.commit()
    return {"id": str(assignment.id), "status": assignment.status}


@router.delete("/assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_assignment(
    assignment_id: UUID,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> None:
    """Refused once learners have submitted, so their work and marks are never lost."""
    assignment = await _own_assignment(session, user, assignment_id)
    if await repo.has_submissions(session, assignment_id):
        raise Conflict("Learners have already submitted this assignment")
    await session.delete(assignment)
    await session.commit()


async def _submittable(
    session: AsyncSession, user: CurrentUser, assignment_id: UUID
) -> tuple[Assignment, Submission | None]:
    """The published assignment, if this learner may still hand in, and the work it would replace."""
    assignment = await repo.get_assignment(session, assignment_id)
    if assignment is None or assignment.status != "published":
        raise NotFound("Published assignment not found")
    await require_course(session, user, assignment.course_id)
    earlier = await repo.get_user_submission(session, assignment_id=assignment_id, user_id=user.user_id, lock=True)
    if earlier is not None and earlier.status == "graded":
        raise Conflict("This assignment has already been graded")
    if earlier is not None and assignment.due_at and datetime.now(UTC) > assignment.due_at:
        raise Conflict("You have already submitted this assignment, and the due date has passed")
    return assignment, earlier


async def _save_submission(
    session: AsyncSession,
    user: CurrentUser,
    assignment: Assignment,
    earlier: Submission | None,
    text: str,
    file_path: str | None = None,
) -> dict:
    """Store the work, in place of what was handed in before, and queue the AI's suggested marks."""
    is_late = bool(assignment.due_at and datetime.now(UTC) > assignment.due_at)
    old_file = earlier.file_path if earlier else None
    if earlier:
        await repo.replace_submission(session, earlier, text_answer=text, file_path=file_path)
        sub = earlier
    else:
        try:
            sub = await repo.add_submission(
                session,
                assignment_id=assignment.id,
                user_id=user.user_id,
                text_answer=text,
                file_path=file_path,
                is_late=is_late,
            )
        except IntegrityError as exc:  # two submits at the same moment
            await session.rollback()
            raise Conflict("You have already submitted this assignment") from exc
    job = await job_repo.enqueue_job(
        session,
        job_type="grading",
        course_id=assignment.course_id,
        created_by=user.user_id,
        payload={
            "course_id": str(assignment.course_id),
            "assignment_id": str(assignment.id),
            "submission_id": str(sub.id),
            "submission_text": text,
        },
    )
    await session.commit()
    if old_file:
        storage.delete(old_file)
    return {"submission_id": str(sub.id), "job_id": str(job.id), "is_late": is_late}


@router.post("/assignments/{assignment_id}/submissions", status_code=status.HTTP_202_ACCEPTED, dependencies=[ai_limit])
async def submit_assignment(
    assignment_id: UUID,
    body: SubmissionCreate,
    user: CurrentUser = Depends(require_role("learner")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment, earlier = await _submittable(session, user, assignment_id)
    return await _save_submission(session, user, assignment, earlier, body.text_answer)


@router.post(
    "/assignments/{assignment_id}/submissions/file", status_code=status.HTTP_202_ACCEPTED, dependencies=[ai_limit]
)
async def submit_assignment_file(
    assignment_id: UUID,
    file: UploadFile,
    user: CurrentUser = Depends(require_role("learner")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Hand in a PDF, DOCX, TXT or MD file. Its text is what gets graded; the trainer can open the file itself."""
    assignment, earlier = await _submittable(session, user, assignment_id)
    path, *_ = await storage.save(file, assignment.course_id)
    try:
        try:
            pages = await asyncio.to_thread(parse_document, path)
        except ParsingError as exc:
            raise ValidationFailed("No text could be read from this file. Scanned pages are not supported.") from exc
        text = "\n\n".join(p.text for p in pages).strip()
        if not text:
            raise ValidationFailed("No text could be read from this file. Scanned pages are not supported.")
        if len(text) > MAX_ANSWER_CHARS:
            raise ValidationFailed(f"The file has {len(text)} characters of text; the limit is {MAX_ANSWER_CHARS}")
        return await _save_submission(session, user, assignment, earlier, text, path)
    except Exception:
        storage.delete(path)
        raise


@router.get("/submissions/{submission_id}/file")
async def download_submission_file(
    submission_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> FileResponse:
    """The handed-in file, for its learner and the staff of its course."""
    sub = await repo.get_submission(session, submission_id)
    assignment = await repo.get_assignment(session, sub.assignment_id) if sub else None
    if sub is None or assignment is None or (not user.is_staff and sub.user_id != user.user_id):
        raise NotFound("Submission not found")
    await require_course(session, user, assignment.course_id)
    if not sub.file_path or not Path(sub.file_path).is_file():
        raise NotFound("This submission has no file")
    suffix = Path(sub.file_path).suffix
    return FileResponse(
        sub.file_path,
        media_type=storage.MIME_TYPES[suffix],
        filename=f"submission-{sub.id}{suffix}",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.get("/assignments/{assignment_id}/my-submission")
async def get_my_submission(
    assignment_id: UUID,
    user: CurrentUser = Depends(require_role("learner")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """The learner's own submission. Marks and feedback appear only once the trainer has finalised them."""
    assignment = await repo.get_assignment(session, assignment_id)
    if assignment is None:
        raise NotFound("Assignment not found")
    await require_course(session, user, assignment.course_id)
    sub = await repo.get_user_submission(session, assignment_id=assignment_id, user_id=user.user_id)
    if sub is None:
        raise NotFound("You have not submitted this assignment")
    graded = sub.status == "graded"
    data: dict = {
        "id": str(sub.id),
        "assignment_id": str(assignment_id),
        "status": "graded" if graded else "submitted",
        "text_answer": sub.text_answer,
        "has_file": sub.file_path is not None,
        "is_late": sub.is_late,
        "can_replace": not graded and not (assignment.due_at and datetime.now(UTC) > assignment.due_at),
        "submitted_at": sub.submitted_at.isoformat(),
        "graded_at": sub.graded_at.isoformat() if graded and sub.graded_at else None,
        "final_marks": float(sub.final_marks) if graded and sub.final_marks is not None else None,
        "max_marks": None,
        "feedback": sub.feedback if graded else None,
        "criteria": [],
    }
    if graded:
        criteria = await repo.list_criteria(session, assignment_id)
        scores = {s.criterion_id: s for s in await repo.list_submission_scores(session, sub.id)}
        data["max_marks"] = float(sum(c.max_marks for c in criteria))
        data["criteria"] = [
            {
                "name": c.name,
                "max_marks": float(c.max_marks),
                "final_score": float(s.final_score) if s and s.final_score is not None else None,
                "comment": s.comment if s else None,
            }
            for c in criteria
            for s in [scores.get(c.id)]
        ]
    return data


@router.get("/assignments/{assignment_id}/submissions")
async def list_submissions(
    assignment_id: UUID,
    p: PageParams = Depends(pagination),
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> Page[dict]:
    """Everything the grading page needs: the learner's text, the AI's suggestion and the trainer's marks."""
    assignment = await repo.get_assignment(session, assignment_id)
    if assignment is None:
        raise NotFound("Assignment not found")
    await require_course(session, user, assignment.course_id)
    rows, total = await paginate(session, repo.submissions_query(assignment_id), p.offset, p.page_size)
    scores = await repo.scores_by_submission(session, [s.id for s in rows])
    names = await repo.learner_names(session, [s.user_id for s in rows])
    items = [
        {
            "id": str(s.id),
            "user_id": str(s.user_id),
            "learner_name": names.get(s.user_id),
            "status": s.status,
            "is_late": s.is_late,
            "submitted_at": s.submitted_at.isoformat(),
            "text_answer": s.text_answer,
            "has_file": s.file_path is not None,
            "final_marks": float(s.final_marks) if s.final_marks is not None else None,
            "feedback": s.feedback,
            "ai_grade": s.ai_grade,
            "scores": [
                {
                    "criterion_id": str(c.criterion_id),
                    "ai_score": float(c.ai_score) if c.ai_score is not None else None,
                    "ai_justification": c.ai_justification,
                    "final_score": float(c.final_score) if c.final_score is not None else None,
                    "comment": c.comment,
                }
                for c in scores.get(s.id, [])
            ],
        }
        for s in rows
    ]
    return Page(items=items, total=total, page=p.page, page_size=p.page_size)


@router.patch("/submissions/{submission_id}/grade")
async def grade_submission(
    submission_id: UUID,
    body: GradeSubmissionRequest,
    user: CurrentUser = Depends(require_role("trainer")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Every criterion needs a mark. Changing an existing grade may send only the marks that change."""
    sub = await repo.get_submission(session, submission_id, lock=True)
    if sub is None:
        raise NotFound("Submission not found")
    assignment = await repo.get_assignment(session, sub.assignment_id)
    if assignment is None:
        raise NotFound("Assignment not found")
    await require_course(session, user, assignment.course_id)
    if body.submitted_at and body.submitted_at != sub.submitted_at:
        raise Conflict("The learner has replaced this work since you opened it. Please read the new version.")
    criteria = {c.id: c for c in await repo.list_criteria(session, sub.assignment_id)}
    existing_scores = {sc.criterion_id: sc for sc in await repo.list_submission_scores(session, submission_id)}

    final = {cid: sc.final_score for cid, sc in existing_scores.items() if sc.final_score is not None}
    for item in body.scores:
        crit = criteria.get(item.criterion_id)
        if crit is None:
            raise Conflict(f"Criterion {item.criterion_id} does not belong to this assignment")
        score_val = Decimal(str(item.final_score)).quantize(Decimal("0.01"))
        if score_val > crit.max_marks:
            raise Conflict(f"Score {score_val} exceeds max_marks {crit.max_marks} for {crit.name}")
        final[crit.id] = score_val
        row = existing_scores.get(item.criterion_id)
        if row is None:
            repo.add_score(
                session,
                submission_id=submission_id,
                assignment_id=sub.assignment_id,
                criterion_id=item.criterion_id,
                final_score=score_val,
                comment=item.comment,
            )
        else:
            row.final_score = score_val
            row.comment = item.comment

    unmarked = [c.name for c in criteria.values() if c.id not in final]
    if unmarked:
        raise ValidationFailed(f"Every criterion needs a mark. Missing: {', '.join(unmarked)}")
    total = sum(final.values(), Decimal("0"))
    sub.final_marks = total
    sub.feedback = body.feedback
    sub.status = "graded"
    sub.graded_by = user.user_id
    sub.graded_at = datetime.now(UTC)
    await session.commit()
    return {"submission_id": str(sub.id), "status": sub.status, "final_marks": float(total)}
