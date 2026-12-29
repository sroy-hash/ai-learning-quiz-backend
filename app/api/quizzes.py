"""Quizzes and questions: HTTP layer only (no database access, no business rules).

Owner: B2
Responsibility: Quiz and question CRUD, generation request, publish, export
Endpoints (Backend Team Guide, API specification):
  POST /courses/{course_id}/quizzes (A,T)
  POST /courses/{course_id}/quizzes/generate (A,T)
  GET /courses/{course_id}/quizzes (A,T,L)
  GET /quizzes/{quiz_id} (A,T)
  PUT /quizzes/{quiz_id} (A,T)
  DELETE /quizzes/{quiz_id} (A,T)
  POST /quizzes/{quiz_id}/questions (A,T)
  PUT /quizzes/{quiz_id}/questions/{question_id} (A,T)
  DELETE /quizzes/{quiz_id}/questions/{question_id} (A,T)
  POST /quizzes/{quiz_id}/questions/{question_id}/regenerate (A,T)
  POST /quizzes/{quiz_id}/questions/reorder (A,T)
  POST /quizzes/{quiz_id}/duplicate (A,T)
  POST /quizzes/{quiz_id}/publish (A,T)
  POST /quizzes/{quiz_id}/unpublish (A,T)
  GET /quizzes/{quiz_id}/export (A,T) [Stretch]
"""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.dependencies import CurrentUser, require_role
from app.core.rate_limit import rate_limit
from app.schemas.common import Page, PageParams, pagination
from app.schemas.documents import JobAccepted
from app.schemas.quizzes import (
    QuestionCreate,
    QuestionOrder,
    QuestionOut,
    QuestionUpdate,
    QuizCreate,
    QuizDetail,
    QuizGenerateRequest,
    QuizOut,
    QuizStatus,
    QuizUpdate,
    RegenerateRequest,
)
from app.services import quizzes as service

router = APIRouter(prefix="", tags=["quizzes"])
router.dependencies.append(Depends(rate_limit()))
anyone = require_role("admin", "trainer", "learner")
staff = require_role("trainer")
ai_limit = Depends(rate_limit("ai"))


@router.post("/courses/{course_id}/quizzes", response_model=QuizDetail, status_code=201)
async def create_quiz(
    course_id: UUID, body: QuizCreate, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)
):
    return await service.create_quiz(db, user, course_id, body)


@router.post(
    "/courses/{course_id}/quizzes/generate", response_model=JobAccepted, status_code=202, dependencies=[ai_limit]
)
async def generate(
    course_id: UUID,
    body: QuizGenerateRequest,
    user: CurrentUser = Depends(staff),
    db: AsyncSession = Depends(get_session),
):
    return await service.generate(db, user, course_id, body)


@router.get("/courses/{course_id}/quizzes", response_model=Page[QuizOut])
async def list_quizzes(
    course_id: UUID,
    status: QuizStatus | None = Query(None),
    p: PageParams = Depends(pagination),
    user: CurrentUser = Depends(anyone),
    db: AsyncSession = Depends(get_session),
):
    return await service.list_quizzes(db, user, course_id, status, p)


@router.get("/quizzes/{quiz_id}", response_model=QuizDetail)
async def get_quiz(quiz_id: UUID, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)):
    return await service.get_quiz(db, user, quiz_id)


@router.put("/quizzes/{quiz_id}", response_model=QuizDetail)
async def update_quiz(
    quiz_id: UUID, body: QuizUpdate, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)
):
    return await service.update_quiz(db, user, quiz_id, body)


@router.delete("/quizzes/{quiz_id}", status_code=204)
async def delete_quiz(quiz_id: UUID, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)):
    await service.delete_quiz(db, user, quiz_id)


@router.post("/quizzes/{quiz_id}/questions", response_model=QuestionOut, status_code=201)
async def add_question(
    quiz_id: UUID, body: QuestionCreate, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)
):
    return await service.add_question(db, user, quiz_id, body)


@router.put("/quizzes/{quiz_id}/questions/{question_id}", response_model=QuestionOut)
async def update_question(
    quiz_id: UUID,
    question_id: UUID,
    body: QuestionUpdate,
    user: CurrentUser = Depends(staff),
    db: AsyncSession = Depends(get_session),
):
    return await service.update_question(db, user, quiz_id, question_id, body)


@router.delete("/quizzes/{quiz_id}/questions/{question_id}", status_code=204)
async def delete_question(
    quiz_id: UUID, question_id: UUID, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)
):
    await service.delete_question(db, user, quiz_id, question_id)


@router.post(
    "/quizzes/{quiz_id}/questions/{question_id}/regenerate",
    response_model=JobAccepted,
    status_code=202,
    dependencies=[ai_limit],
)
async def regenerate(
    quiz_id: UUID,
    question_id: UUID,
    body: RegenerateRequest | None = None,
    user: CurrentUser = Depends(staff),
    db: AsyncSession = Depends(get_session),
):
    return await service.regenerate(db, user, quiz_id, question_id, body.hint if body else None)


@router.post("/quizzes/{quiz_id}/questions/reorder", response_model=QuizDetail)
async def reorder(
    quiz_id: UUID, body: QuestionOrder, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)
):
    return await service.reorder(db, user, quiz_id, body.question_ids)


@router.post("/quizzes/{quiz_id}/duplicate", response_model=QuizDetail, status_code=201)
async def duplicate(quiz_id: UUID, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)):
    return await service.duplicate(db, user, quiz_id)


@router.post("/quizzes/{quiz_id}/publish", response_model=QuizDetail)
async def publish(quiz_id: UUID, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)):
    return await service.publish(db, user, quiz_id)


@router.post("/quizzes/{quiz_id}/unpublish", response_model=QuizDetail)
async def unpublish(quiz_id: UUID, user: CurrentUser = Depends(staff), db: AsyncSession = Depends(get_session)):
    return await service.unpublish(db, user, quiz_id)


@router.get("/quizzes/{quiz_id}/export")
async def export(
    quiz_id: UUID,
    format: Literal["csv", "json"] = Query("csv"),
    user: CurrentUser = Depends(staff),
    db: AsyncSession = Depends(get_session),
):
    body = await (service.export_json if format == "json" else service.export_csv)(db, user, quiz_id)
    headers = {"Content-Disposition": f'attachment; filename="quiz-{quiz_id}.{format}"'}
    kind = "application/json" if format == "json" else "text/csv; charset=utf-8"
    return Response(body, media_type=kind, headers=headers)
