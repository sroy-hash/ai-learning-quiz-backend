"""``GET /api/v1/workspace``: the lists and dashboards of the signed-in user in one request."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.dependencies import CurrentUser, get_current_user
from app.core.rate_limit import rate_limit
from app.schemas.workspace import WorkspaceOut
from app.services import workspace as service

router = APIRouter(prefix="", tags=["workspace"])
router.dependencies.append(Depends(rate_limit()))


@router.get("/workspace", response_model=WorkspaceOut)
async def get_workspace(
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> WorkspaceOut:
    return await service.load(session, user)
