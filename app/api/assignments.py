import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, require_any_role, require_learner, require_staff
from app.db.dependencies import get_db
from app.schemas.assignment import (
    AssignmentCreate,
    AssignmentDetail,
    AssignmentGenerateRequest,
    AssignmentOut,
    AssignmentUpdate,
    GradeUpdate,
    SubmissionCreate,
    SubmissionOut,
)
from app.schemas.common import Page
from app.schemas.job import JobOut
from app.services import assignment_service


router = APIRouter(tags=["Assignments"])


@router.post(
    "/courses/{course_id}/assignments/generate",
    response_model=JobOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def generate_assignment(
    course_id: uuid.UUID,
    data: AssignmentGenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    return await assignment_service.request_assignment_generation(
        db, course_id, data, current_user
    )


@router.post(
    "/courses/{course_id}/assignments",
    response_model=AssignmentDetail,
    status_code=status.HTTP_201_CREATED,
)
async def create_assignment(
    course_id: uuid.UUID,
    data: AssignmentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    return await assignment_service.create_assignment(db, course_id, data, current_user)


@router.get("/courses/{course_id}/assignments", response_model=Page[AssignmentOut])
async def list_assignments(
    course_id: uuid.UUID,
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    return await assignment_service.get_course_assignments(
        db, course_id, status_filter, page, page_size, current_user
    )


@router.get("/assignments/{assignment_id}", response_model=AssignmentDetail)
async def get_assignment(
    assignment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    return await assignment_service.get_assignment_detail(db, assignment_id, current_user)


@router.put("/assignments/{assignment_id}", response_model=AssignmentDetail)
async def update_assignment(
    assignment_id: uuid.UUID,
    data: AssignmentUpdate,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await assignment_service.update_assignment(db, assignment_id, data, _current_user)


@router.post("/assignments/{assignment_id}/publish", response_model=AssignmentDetail)
async def publish_assignment(
    assignment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await assignment_service.publish_assignment(db, assignment_id, _current_user)


@router.post(
    "/assignments/{assignment_id}/submissions",
    response_model=SubmissionOut,
    status_code=status.HTTP_201_CREATED,
)
async def submit_assignment(
    assignment_id: uuid.UUID,
    data: SubmissionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_learner),
):
    return await assignment_service.submit_assignment(db, assignment_id, data, current_user)


@router.get(
    "/assignments/{assignment_id}/submissions",
    response_model=Page[SubmissionOut],
)
async def list_submissions(
    assignment_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await assignment_service.get_assignment_submissions(
        db, assignment_id, page, page_size, _current_user
    )


@router.patch("/submissions/{submission_id}/grade", response_model=SubmissionOut)
async def grade_submission(
    submission_id: uuid.UUID,
    data: GradeUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    return await assignment_service.grade_submission(db, submission_id, data, current_user)
