"""Job status endpoint: GET /api/v1/jobs/{job_id} (creator or admin/super_admin only)."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.dependencies import CurrentUser, get_current_user
from app.core.errors import Forbidden, NotFound
from app.repositories import jobs as repo

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}")
async def get_job_status(
    job_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    job = await repo.get_job(session, job_id)
    if job is None:
        raise NotFound("Job not found")
    if not user.is_admin and job.created_by != user.user_id:
        raise Forbidden("Not allowed to inspect this job")
    return {
        "id": str(job.id),
        "type": job.type,
        "status": job.status,
        "course_id": str(job.course_id) if job.course_id else None,
        "attempts": job.attempts,
        "max_attempts": job.max_attempts,
        "result": job.result,
        "error": job.error,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
    }
