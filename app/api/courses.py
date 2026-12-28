"""Courses, topics and enrolments: HTTP layer only (no database access, no business rules).

Owner: B2
Responsibility: Courses, topics, enrolments
Endpoints (Backend Team Guide, API specification):
  GET /courses (A,T,L)
  POST /courses (A,T)
  GET /courses/{course_id} (A,T,L)
  PATCH /courses/{course_id} (A,T)
  DELETE /courses/{course_id} (A,T)
  GET /courses/{course_id}/topics (A,T,L)
  POST /courses/{course_id}/topics (A,T)
  PATCH /topics/{topic_id} (A,T)
  DELETE /topics/{topic_id} (A,T)
  GET /learners (A,T)
  GET /courses/{course_id}/enrollments (A,T)
  POST /courses/{course_id}/enrollments (A,T)
  DELETE /courses/{course_id}/enrollments/{user_id} (A,T)
"""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.dependencies import CurrentUser, require_role
from app.core.rate_limit import rate_limit
from app.schemas.common import Page, PageParams, pagination
from app.schemas.courses import (
    CourseCreate,
    CourseDetail,
    CourseOut,
    CourseUpdate,
    EnrollmentOut,
    EnrollRequest,
    LearnerOut,
    TopicCreate,
    TopicOut,
    TopicUpdate,
)
from app.services import courses as service
from app.services import storage

router = APIRouter(prefix="", tags=["courses"])
router.dependencies.append(Depends(rate_limit()))
anyone = require_role("admin", "trainer", "learner")
staff = require_role("trainer")


@router.get("/courses", response_model=Page[CourseOut])
async def list_courses(
    p: PageParams = Depends(pagination), user: CurrentUser = Depends(anyone), db: AsyncSession = Depends(get_session)
):
    return await service.list_courses(db, user, p)


@router.post("/courses", response_model=CourseOut, status_code=201)
async def create_course(
    body: CourseCreate, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)
):
    return await service.create_course(db, user, body)


@router.get("/courses/{course_id}", response_model=CourseDetail)
async def get_course(course_id: UUID, user: CurrentUser = Depends(anyone), db: AsyncSession = Depends(get_session)):
    return await service.course_detail(db, user, course_id)


@router.patch("/courses/{course_id}", response_model=CourseOut)
async def update_course(
    course_id: UUID, body: CourseUpdate, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)
):
    return await service.update_course(db, user, course_id, body)


@router.delete("/courses/{course_id}", status_code=204)
async def delete_course(course_id: UUID, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)):
    for path in await service.delete_course(db, user, course_id):
        storage.delete(path)


@router.get("/courses/{course_id}/topics", response_model=list[TopicOut])
async def list_topics(course_id: UUID, user: CurrentUser = Depends(anyone), db: AsyncSession = Depends(get_session)):
    return await service.list_topics(db, user, course_id)


@router.post("/courses/{course_id}/topics", response_model=TopicOut, status_code=201)
async def create_topic(
    course_id: UUID, body: TopicCreate, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)
):
    return await service.create_topic(db, user, course_id, body)


@router.patch("/topics/{topic_id}", response_model=TopicOut)
async def update_topic(
    topic_id: UUID, body: TopicUpdate, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)
):
    return await service.update_topic(db, user, topic_id, body)


@router.delete("/topics/{topic_id}", status_code=204)
async def delete_topic(topic_id: UUID, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)):
    await service.delete_topic(db, user, topic_id)


@router.get("/learners", response_model=Page[LearnerOut])
async def list_learners(
    search: str | None = Query(None, alias="q", max_length=200),
    p: PageParams = Depends(pagination),
    _: CurrentUser = Depends(staff),
    db: AsyncSession = Depends(get_session),
):
    return await service.list_learners(db, search, p)


@router.get("/courses/{course_id}/enrollments", response_model=Page[EnrollmentOut])
async def list_enrollments(
    course_id: UUID,
    p: PageParams = Depends(pagination),
    user: CurrentUser = Depends(staff),
    db: AsyncSession = Depends(get_session),
):
    return await service.list_enrollments(db, user, course_id, p)


@router.post("/courses/{course_id}/enrollments", response_model=list[EnrollmentOut], status_code=201)
async def enroll(
    course_id: UUID, body: EnrollRequest, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)
):
    return await service.enroll(db, user, course_id, body)


@router.delete("/courses/{course_id}/enrollments/{user_id}", status_code=204)
async def unenroll(
    course_id: UUID, user_id: UUID, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)
):
    await service.unenroll(db, user, course_id, user_id)
