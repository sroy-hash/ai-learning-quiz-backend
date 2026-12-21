import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, require_any_role, require_staff
from app.core.errors import bad_request
from app.db.dependencies import get_db
from app.schemas.common import Page
from app.schemas.job import JobOut
from app.schemas.quiz import (
    QuestionCreate,
    QuestionOut,
    QuestionRegenerateRequest,
    QuestionUpdate,
    QuizCreate,
    QuizDetail,
    QuizGenerateRequest,
    QuizOut,
    QuizUpdate,
)
from app.services import quiz_service


router = APIRouter(tags=["Quizzes"])


@router.post(
    "/courses/{course_id}/quizzes/generate",
    response_model=JobOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def generate_quiz(
    course_id: uuid.UUID,
    data: QuizGenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    return await quiz_service.request_quiz_generation(db, course_id, data, current_user)


@router.post(
    "/courses/{course_id}/quizzes",
    response_model=QuizDetail,
    status_code=status.HTTP_201_CREATED,
)
async def create_quiz(
    course_id: uuid.UUID,
    data: QuizCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    return await quiz_service.create_quiz(db, course_id, data, current_user)


@router.get("/courses/{course_id}/quizzes", response_model=Page[QuizOut])
async def list_course_quizzes(
    course_id: uuid.UUID,
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    return await quiz_service.get_course_quizzes(
        db=db,
        course_id=course_id,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
        current_user=current_user,
    )


@router.get("/quizzes/{quiz_id}", response_model=QuizDetail)
async def get_quiz(
    quiz_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await quiz_service.get_quiz_detail(db, quiz_id, _current_user)


@router.put("/quizzes/{quiz_id}", response_model=QuizDetail)
async def update_quiz(
    quiz_id: uuid.UUID,
    data: QuizUpdate,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await quiz_service.update_quiz(db, quiz_id, data, _current_user)


@router.delete("/quizzes/{quiz_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_quiz(
    quiz_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    await quiz_service.delete_quiz(db, quiz_id, _current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/quizzes/{quiz_id}/questions",
    response_model=QuestionOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_question(
    quiz_id: uuid.UUID,
    data: QuestionCreate,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await quiz_service.add_question(db, quiz_id, data, _current_user)


@router.put("/quizzes/{quiz_id}/questions/{question_id}", response_model=QuestionOut)
async def update_question(
    quiz_id: uuid.UUID,
    question_id: uuid.UUID,
    data: QuestionUpdate,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await quiz_service.update_question(db, quiz_id, question_id, data, _current_user)


@router.delete(
    "/quizzes/{quiz_id}/questions/{question_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_question(
    quiz_id: uuid.UUID,
    question_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    await quiz_service.delete_question(db, quiz_id, question_id, _current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/quizzes/{quiz_id}/questions/{question_id}/regenerate",
    response_model=JobOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def regenerate_question(
    quiz_id: uuid.UUID,
    question_id: uuid.UUID,
    data: QuestionRegenerateRequest | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_staff),
):
    hint = data.hint if data is not None else None
    return await quiz_service.request_question_regeneration(
        db=db,
        quiz_id=quiz_id,
        question_id=question_id,
        hint=hint,
        current_user=current_user,
    )


@router.post("/quizzes/{quiz_id}/publish", response_model=QuizDetail)
async def publish_quiz(
    quiz_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await quiz_service.publish_quiz(db, quiz_id, _current_user)


@router.post("/quizzes/{quiz_id}/unpublish", response_model=QuizDetail)
async def unpublish_quiz(
    quiz_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    return await quiz_service.unpublish_quiz(db, quiz_id, _current_user)


@router.get("/quizzes/{quiz_id}/export")
async def export_quiz(
    quiz_id: uuid.UUID,
    export_format: str = Query(default="json", alias="format"),
    db: AsyncSession = Depends(get_db),
    _current_user: CurrentUser = Depends(require_staff),
):
    fmt = export_format.lower()
    if fmt not in ("json", "csv"):
        raise bad_request("Invalid export format. Allowed values: json, csv.")

    detail = await quiz_service.get_quiz_detail(db, quiz_id, _current_user)
    if fmt == "csv":
        csv_text = quiz_service.export_quiz_csv(detail)
        return PlainTextResponse(
            content=csv_text,
            media_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="quiz-{quiz_id}.csv"'
            },
        )
    return detail
