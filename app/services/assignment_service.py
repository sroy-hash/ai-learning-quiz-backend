import uuid
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser
from app.core.errors import bad_request, conflict, not_found
from app.core.rbac import ensure_course_access
from app.models.assignment import (
    Assignment,
    AssignmentCriterion,
    Submission,
    SubmissionScore,
)
from app.models.job import AIJob
from app.repositories.assignment_repository import (
    get_assignment_by_id,
    get_existing_submission,
    get_submission_by_id,
    list_assignments,
    list_criteria_for_assignment,
    list_scores_for_submissions,
    list_submissions_for_assignment,
)
from app.repositories.attempt_repository import is_user_enrolled
from app.repositories.quiz_repository import course_exists, topic_belongs_to_course
from app.schemas.assignment import (
    AssignmentCreate,
    AssignmentDetail,
    AssignmentGenerateRequest,
    AssignmentOut,
    AssignmentUpdate,
    CriterionOut,
    GradeUpdate,
    SubmissionCreate,
    SubmissionOut,
    SubmissionScoreOut,
)
from app.schemas.common import Page
from app.services.job_service import enqueue_job


VALID_ASSIGNMENT_STATUSES = ("draft", "published", "archived")


def _to_detail(
    assignment: Assignment,
    criteria: list[AssignmentCriterion],
    include_model_answer: bool,
) -> AssignmentDetail:
    return AssignmentDetail(
        id=assignment.id,
        course_id=assignment.course_id,
        title=assignment.title,
        instructions=assignment.instructions,
        tasks=assignment.tasks or [],
        status=assignment.status,
        due_at=assignment.due_at,
        created_by=assignment.created_by,
        created_at=assignment.created_at,
        updated_at=assignment.updated_at,
        # Security rule: learners NEVER see the marking guide (model_answer)
        model_answer=assignment.model_answer if include_model_answer else None,
        criteria=[CriterionOut.model_validate(c) for c in criteria],
    )


def _build_submission_out(
    submission: Submission,
    learner_name: str | None,
    scores: list[SubmissionScore],
    criteria_map: dict[uuid.UUID, AssignmentCriterion],
    grading_job_id: uuid.UUID | None = None,
) -> SubmissionOut:
    score_items = []
    for s in scores:
        crit = criteria_map.get(s.criterion_id)
        score_items.append(
            SubmissionScoreOut(
                criterion_id=s.criterion_id,
                criterion_name=crit.name if crit else None,
                max_marks=crit.max_marks if crit else None,
                ai_score=s.ai_score,
                ai_justification=s.ai_justification,
                final_score=s.final_score,
                comment=s.comment,
            )
        )

    return SubmissionOut(
        id=submission.id,
        assignment_id=submission.assignment_id,
        user_id=submission.user_id,
        learner_name=learner_name,
        text_answer=submission.text_answer,
        file_path=submission.file_path,
        is_late=submission.is_late,
        status=submission.status,
        ai_grade=submission.ai_grade,
        final_marks=submission.final_marks,
        feedback=submission.feedback,
        graded_by=submission.graded_by,
        submitted_at=submission.submitted_at,
        graded_at=submission.graded_at,
        updated_at=submission.updated_at,
        scores=score_items,
        grading_job_id=grading_job_id,
    )


async def request_assignment_generation(
    db: AsyncSession,
    course_id: uuid.UUID,
    data: AssignmentGenerateRequest,
    current_user: CurrentUser,
) -> AIJob:
    await ensure_course_access(db, course_id, current_user)

    for topic_id in data.topics:
        if not await topic_belongs_to_course(db, topic_id, course_id):
            raise bad_request(f"Topic {topic_id} does not belong to this course.")

    payload = {
        "course_id": str(course_id),
        "topics": [str(t) for t in data.topics],
        "task_count": data.task_count,
        "title": data.title,
    }
    return await enqueue_job(
        db=db,
        job_type="assignment_generation",
        payload=payload,
        course_id=course_id,
        created_by=current_user.id,
    )


async def create_assignment(
    db: AsyncSession,
    course_id: uuid.UUID,
    data: AssignmentCreate,
    current_user: CurrentUser,
) -> AssignmentDetail:
    await ensure_course_access(db, course_id, current_user)

    assignment = Assignment(
        course_id=course_id,
        title=data.title.strip(),
        instructions=data.instructions.strip(),
        tasks=data.tasks,
        model_answer=data.model_answer,
        status="draft",
        due_at=data.due_at,
        created_by=current_user.id,
    )
    db.add(assignment)
    await db.flush()

    created_criteria = []
    for idx, crit in enumerate(data.criteria, start=1):
        row = AssignmentCriterion(
            assignment_id=assignment.id,
            position=crit.position if crit.position is not None else idx,
            name=crit.name.strip(),
            description=crit.description,
            max_marks=crit.max_marks,
        )
        db.add(row)
        created_criteria.append(row)

    await db.commit()
    await db.refresh(assignment)
    for row in created_criteria:
        await db.refresh(row)

    return _to_detail(assignment, created_criteria, include_model_answer=True)


async def get_course_assignments(
    db: AsyncSession,
    course_id: uuid.UUID,
    status_filter: str | None,
    page: int,
    page_size: int,
    current_user: CurrentUser,
) -> Page[AssignmentOut]:
    await ensure_course_access(db, course_id, current_user)

    if status_filter is not None and status_filter not in VALID_ASSIGNMENT_STATUSES:
        raise bad_request(
            f"Invalid status filter. Allowed: {', '.join(VALID_ASSIGNMENT_STATUSES)}."
        )

    effective_status = "published" if current_user.is_learner else status_filter
    rows, total = await list_assignments(db, course_id, effective_status, page, page_size)
    items = [AssignmentOut.model_validate(a) for a in rows]
    return Page(items=items, total=total, page=page, page_size=page_size)


async def get_assignment_detail(
    db: AsyncSession,
    assignment_id: uuid.UUID,
    current_user: CurrentUser,
) -> AssignmentDetail:
    assignment = await get_assignment_by_id(db, assignment_id)
    if assignment is None:
        raise not_found("Assignment not found.")

    if current_user.is_learner and assignment.status != "published":
        raise not_found("Assignment not found.")
    await ensure_course_access(db, assignment.course_id, current_user, message="Assignment not found.")

    criteria = await list_criteria_for_assignment(db, assignment_id)
    return _to_detail(
        assignment,
        criteria,
        include_model_answer=current_user.is_staff,
    )


async def update_assignment(
    db: AsyncSession,
    assignment_id: uuid.UUID,
    data: AssignmentUpdate,
    current_user: CurrentUser | None = None,
) -> AssignmentDetail:
    assignment = await get_assignment_by_id(db, assignment_id)
    if assignment is None:
        raise not_found("Assignment not found.")
    if current_user is not None:
        await ensure_course_access(db, assignment.course_id, current_user, message="Assignment not found.")

    if assignment.status != "draft":
        raise conflict("Only draft assignments can be updated.")

    updates = data.model_dump(exclude_unset=True)
    if "title" in updates:
        if not updates["title"] or not updates["title"].strip():
            raise bad_request("Assignment title cannot be blank.")
        assignment.title = updates["title"].strip()
    if "instructions" in updates:
        if not updates["instructions"] or not updates["instructions"].strip():
            raise bad_request("Assignment instructions cannot be blank.")
        assignment.instructions = updates["instructions"].strip()
    if "tasks" in updates and updates["tasks"] is not None:
        assignment.tasks = updates["tasks"]
    if "model_answer" in updates:
        assignment.model_answer = updates["model_answer"]
    if "due_at" in updates:
        assignment.due_at = updates["due_at"]

    if data.criteria is not None:
        old_criteria = await list_criteria_for_assignment(db, assignment_id)
        for old_row in old_criteria:
            await db.delete(old_row)
        await db.flush()

        for idx, crit in enumerate(data.criteria, start=1):
            db.add(
                AssignmentCriterion(
                    assignment_id=assignment.id,
                    position=crit.position if crit.position is not None else idx,
                    name=crit.name.strip(),
                    description=crit.description,
                    max_marks=crit.max_marks,
                )
            )

    await db.commit()
    await db.refresh(assignment)
    criteria = await list_criteria_for_assignment(db, assignment_id)
    return _to_detail(assignment, criteria, include_model_answer=True)


async def publish_assignment(
    db: AsyncSession,
    assignment_id: uuid.UUID,
    current_user: CurrentUser | None = None,
) -> AssignmentDetail:
    assignment = await get_assignment_by_id(db, assignment_id)
    if assignment is None:
        raise not_found("Assignment not found.")
    if current_user is not None:
        await ensure_course_access(db, assignment.course_id, current_user, message="Assignment not found.")

    assignment.status = "published"
    await db.commit()
    await db.refresh(assignment)
    criteria = await list_criteria_for_assignment(db, assignment_id)
    return _to_detail(assignment, criteria, include_model_answer=True)


async def submit_assignment(
    db: AsyncSession,
    assignment_id: uuid.UUID,
    data: SubmissionCreate,
    current_user: CurrentUser,
) -> SubmissionOut:
    assignment = await get_assignment_by_id(db, assignment_id)
    if assignment is None or assignment.status != "published":
        raise not_found("Published assignment not found.")

    if not await is_user_enrolled(db, assignment.course_id, current_user.id):
        raise not_found("Published assignment not found.")

    existing = await get_existing_submission(db, assignment_id, current_user.id)
    if existing is not None:
        raise conflict("You have already submitted this assignment.")

    now = datetime.now(timezone.utc)
    is_late = assignment.due_at is not None and now > assignment.due_at

    submission = Submission(
        assignment_id=assignment.id,
        user_id=current_user.id,
        text_answer=data.text_answer.strip() if data.text_answer else None,
        file_path=data.file_path.strip() if data.file_path else None,
        is_late=is_late,
        status="submitted",
        submitted_at=now,
    )
    db.add(submission)
    try:
        await db.flush()
    except IntegrityError as error:
        await db.rollback()
        raise conflict("You have already submitted this assignment.") from error

    # Queue AI grading job in the same transaction so submission and job stay in sync
    grading_job = await enqueue_job(
        db=db,
        job_type="grading",
        payload={
            "submission_id": str(submission.id),
            "assignment_id": str(assignment.id),
        },
        course_id=assignment.course_id,
        created_by=current_user.id,
        commit=False,
    )

    await db.commit()
    await db.refresh(submission)

    criteria = await list_criteria_for_assignment(db, assignment.id)
    criteria_map = {c.id: c for c in criteria}
    return _build_submission_out(
        submission=submission,
        learner_name=current_user.full_name,
        scores=[],
        criteria_map=criteria_map,
        grading_job_id=grading_job.id,
    )


async def get_assignment_submissions(
    db: AsyncSession,
    assignment_id: uuid.UUID,
    page: int,
    page_size: int,
    current_user: CurrentUser | None = None,
) -> Page[SubmissionOut]:
    assignment = await get_assignment_by_id(db, assignment_id)
    if assignment is None:
        raise not_found("Assignment not found.")
    if current_user is not None:
        await ensure_course_access(db, assignment.course_id, current_user, message="Assignment not found.")

    rows, total = await list_submissions_for_assignment(db, assignment_id, page, page_size)
    sub_ids = [sub.id for sub, _name in rows]
    all_scores = await list_scores_for_submissions(db, sub_ids)
    scores_by_sub: dict[uuid.UUID, list[SubmissionScore]] = {}
    for s in all_scores:
        scores_by_sub.setdefault(s.submission_id, []).append(s)

    criteria = await list_criteria_for_assignment(db, assignment_id)
    criteria_map = {c.id: c for c in criteria}

    items = [
        _build_submission_out(
            submission=sub,
            learner_name=learner_name,
            scores=scores_by_sub.get(sub.id, []),
            criteria_map=criteria_map,
        )
        for sub, learner_name in rows
    ]
    return Page(items=items, total=total, page=page, page_size=page_size)


async def grade_submission(
    db: AsyncSession,
    submission_id: uuid.UUID,
    data: GradeUpdate,
    current_user: CurrentUser,
) -> SubmissionOut:
    submission = await get_submission_by_id(db, submission_id)
    if submission is None:
        raise not_found("Submission not found.")
    assignment = await get_assignment_by_id(db, submission.assignment_id)
    if assignment is None:
        raise not_found("Submission not found.")
    await ensure_course_access(db, assignment.course_id, current_user, message="Submission not found.")

    criteria = await list_criteria_for_assignment(db, submission.assignment_id)
    criteria_map = {c.id: c for c in criteria}

    existing_scores = await list_scores_for_submissions(db, [submission.id])
    score_map = {s.criterion_id: s for s in existing_scores}

    for item in data.criterion_scores:
        crit = criteria_map.get(item.criterion_id)
        if crit is None:
            raise bad_request(f"Criterion {item.criterion_id} does not belong to this assignment.")
        if item.final_score > crit.max_marks:
            raise bad_request(
                f"final_score ({item.final_score}) exceeds max_marks ({crit.max_marks}) for '{crit.name}'."
            )

        existing = score_map.get(item.criterion_id)
        if existing is None:
            new_score = SubmissionScore(
                submission_id=submission.id,
                assignment_id=submission.assignment_id,
                criterion_id=item.criterion_id,
                final_score=item.final_score,
                comment=item.comment,
            )
            db.add(new_score)
            score_map[item.criterion_id] = new_score
        else:
            existing.final_score = item.final_score
            existing.comment = item.comment

    submission.final_marks = data.final_marks
    submission.feedback = data.feedback
    submission.status = "graded"
    submission.graded_by = current_user.id
    submission.graded_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(submission)

    updated_scores = await list_scores_for_submissions(db, [submission.id])
    return _build_submission_out(
        submission=submission,
        learner_name=None,
        scores=updated_scores,
        criteria_map=criteria_map,
    )
