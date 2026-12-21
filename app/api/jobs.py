import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, require_any_role
from app.db.dependencies import get_db
from app.schemas.job import JobOut
from app.services.job_service import get_job_for_user


router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.get("/{job_id}", response_model=JobOut)
async def get_job_status(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    job = await get_job_for_user(db, job_id, current_user)
    return job
