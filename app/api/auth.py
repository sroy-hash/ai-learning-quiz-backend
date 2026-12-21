"""Authentication HTTP layer (single organisation: Nisum).

Endpoints:
  POST /auth/login (Public)
  POST /auth/refresh (Public)
  POST /auth/logout (Authenticated)
  GET  /auth/me (Authenticated)
  POST /auth/accept-invite (Public)
"""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.dependencies import CurrentUser, get_current_user
from app.schemas.auth import (
    AcceptInviteRequest,
    AuthResponse,
    LoginRequest,
    MeResponse,
    RefreshRequest,
)
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_meta(request: Request) -> tuple[str | None, str | None]:
    user_agent = request.headers.get("user-agent")
    ip_address = request.client.host if request.client else None
    return user_agent, ip_address


@router.post("/login", response_model=AuthResponse)
async def login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_session),
):
    ua, ip = _client_meta(request)
    return await AuthService(db).login(body, user_agent=ua, ip_address=ip)


@router.post("/refresh", response_model=AuthResponse)
async def refresh(
    body: RefreshRequest,
    request: Request,
    db: AsyncSession = Depends(get_session),
):
    ua, ip = _client_meta(request)
    return await AuthService(db).refresh(body.refresh_token, user_agent=ua, ip_address=ip)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    body: RefreshRequest,
    _user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    await AuthService(db).logout(body.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=MeResponse)
async def me(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    return await AuthService(db).get_current_user(user.user_id)


@router.post("/accept-invite", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def accept_invite(
    body: AcceptInviteRequest,
    request: Request,
    db: AsyncSession = Depends(get_session),
):
    ua, ip = _client_meta(request)
    return await AuthService(db).accept_invite(body, user_agent=ua, ip_address=ip)
