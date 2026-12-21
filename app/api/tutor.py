import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, require_any_role
from app.db.dependencies import get_db
from app.schemas.common import Page
from app.schemas.tutor import (
    ConversationCreate,
    ConversationDetail,
    ConversationOut,
    MessageCreate,
)
from app.services import tutor_service


router = APIRouter(tags=["Tutor"])


@router.post(
    "/courses/{course_id}/tutor/conversations",
    response_model=ConversationOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    course_id: uuid.UUID,
    data: ConversationCreate | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    return await tutor_service.create_conversation(db, course_id, data, current_user)


@router.get(
    "/courses/{course_id}/tutor/conversations",
    response_model=Page[ConversationOut],
)
async def list_conversations(
    course_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    return await tutor_service.list_conversations(
        db, course_id, current_user, page, page_size
    )


@router.get(
    "/tutor/conversations/{conversation_id}",
    response_model=ConversationDetail,
)
async def get_conversation(
    conversation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    return await tutor_service.get_conversation_detail(
        db, conversation_id, current_user
    )


@router.post("/tutor/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: uuid.UUID,
    data: MessageCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    _conv, stream = await tutor_service.send_message_and_stream(
        db, conversation_id, data.content, current_user
    )
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


@router.delete(
    "/tutor/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_conversation(
    conversation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    await tutor_service.delete_conversation(db, conversation_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
