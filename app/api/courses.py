import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import (
    CurrentUser,
    require_any_role,
    require_staff,
)
from app.db.dependencies import get_db
from app.schemas.common import Page
from app.schemas.course import (
    CourseCreate,
    CourseDetail,
    CourseOut,
    CourseUpdate,
    EnrollRequest,
    EnrollmentOut,
    TopicCreate,
    TopicOut,
    TopicUpdate,
)
from app.services import course_service


router = APIRouter(tags=["Courses"])


@router.get("/courses", response_model=Page[CourseOut])
async def list_courses(
    status_filter: str | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None, description="Search by course title"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    return await course_service.get_courses(db, status_filter, q, page, page_size, current_user)


@router.post("/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
async def create_course(
    data: CourseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    return await course_service.create_course(db, data, current_user)


@router.get("/courses/{course_id}", response_model=CourseDetail)
async def get_course(
    course_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    return await course_service.get_course_detail(db, course_id, current_user)


@router.patch("/courses/{course_id}", response_model=CourseOut)
async def update_course(
    course_id: uuid.UUID,
    data: CourseUpdate,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await course_service.update_course(db, course_id, data, _current_user)


@router.delete("/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course(
    course_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    await course_service.delete_course(db, course_id, _current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/courses/{course_id}/topics", response_model=list[TopicOut])
async def list_topics(
    course_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    return await course_service.get_course_topics(db, course_id, current_user)


@router.post(
    "/courses/{course_id}/topics",
    response_model=TopicOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_topic(
    course_id: uuid.UUID,
    data: TopicCreate,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await course_service.create_topic(db, course_id, data, _current_user)


@router.patch("/topics/{topic_id}", response_model=TopicOut)
async def update_topic(
    topic_id: uuid.UUID,
    data: TopicUpdate,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await course_service.update_topic(db, topic_id, data, _current_user)


@router.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_topic(
    topic_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    await course_service.delete_topic(db, topic_id, _current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/courses/{course_id}/enrollments", response_model=Page[EnrollmentOut])
async def list_enrollments(
    course_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await course_service.get_course_enrollments(db, course_id, page, page_size, _current_user)


@router.post(
    "/courses/{course_id}/enrollments",
    response_model=list[EnrollmentOut],
    status_code=status.HTTP_201_CREATED,
)
async def enroll_users(
    course_id: uuid.UUID,
    data: EnrollRequest,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    return await course_service.enroll_users(db, course_id, data, current_user)


@router.delete(
    "/courses/{course_id}/enrollments/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_enrollment(
    course_id: uuid.UUID,
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    await course_service.remove_enrollment(db, course_id, user_id, _current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
