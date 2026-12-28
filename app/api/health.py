"""GET /health: 200 when the API, the database and the background worker respond (used by Docker). Owner: B1."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.repositories.jobs import worker_is_silent

router = APIRouter(tags=["health"])


def _unavailable(message: str) -> JSONResponse:
    return JSONResponse(
        status_code=503, content={"error": {"code": "service_unavailable", "message": message, "details": []}}
    )


@router.get("/health")
async def health(session: AsyncSession = Depends(get_session)) -> JSONResponse:
    try:
        silent = await worker_is_silent(session)
    except (SQLAlchemyError, OSError):
        return _unavailable("Database unreachable")
    if silent:
        return _unavailable("The background worker is not picking up jobs")
    return JSONResponse(status_code=200, content={"status": "ok"})
