"""GET /health: 200 when the API and the database respond (used by Docker and CI). Owner: B1."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(session: AsyncSession = Depends(get_session)) -> JSONResponse:
    try:
        await session.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError):
        return JSONResponse(
            status_code=503,
            content={"error": {"code": "service_unavailable", "message": "Database unreachable", "details": []}},
        )
    return JSONResponse(status_code=200, content={"status": "ok"})
