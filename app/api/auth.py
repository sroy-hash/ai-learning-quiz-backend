"""Authentication HTTP layer (single organisation: Nisum).

Endpoints:
  POST /auth/login (Public)
  POST /auth/refresh (Public)
  POST /auth/logout (Authenticated)
  GET  /auth/me (Authenticated)
  PATCH /auth/me (Authenticated)
  POST /auth/change-password (Authenticated)
  POST /auth/forgot-password (Public)
  POST /auth/reset-password (Public, needs the one-time link from the email or an admin)
  POST /auth/accept-invite (Public)
"""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.dependencies import CurrentUser, get_current_user
from app.core.rate_limit import check_password_guesses, record_wrong_password
from app.schemas.auth import (
    AcceptInviteRequest,
    AuthResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MeResponse,
    ProfileUpdate,
    RefreshRequest,
    ResetPasswordRequest,
)
from app.services.auth import AuthService
from app.services.email import send_password_reset_email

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
    check_password_guesses(body.email, ip)
    try:
        return await AuthService(db).login(body, user_agent=ua, ip_address=ip)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            record_wrong_password(body.email, ip)
        raise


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


@router.patch("/me", response_model=MeResponse)
async def update_me(
    body: ProfileUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    return await AuthService(db).update_profile(user.user_id, body.name)


@router.post("/change-password", response_model=AuthResponse)
async def change_password(
    body: ChangePasswordRequest,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    ua, ip = _client_meta(request)
    check_password_guesses(str(user.user_id), ip)
    try:
        return await AuthService(db).change_password(user.user_id, body, user_agent=ua, ip_address=ip)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_400_BAD_REQUEST:
            record_wrong_password(str(user.user_id), ip)
        raise


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(
    body: ForgotPasswordRequest, background: BackgroundTasks, db: AsyncSession = Depends(get_session)
) -> dict:
    """Always the same answer, sent before the email, so nobody can find out which addresses have accounts."""
    mail = await AuthService(db).reset_email_for(body.email)
    if mail is not None:
        background.add_task(send_password_reset_email, **mail)
    return {"detail": "If the account exists and email is set up, a reset link is on its way."}


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(body: ResetPasswordRequest, db: AsyncSession = Depends(get_session)):
    await AuthService(db).reset_password(body.token, body.password)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/accept-invite", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def accept_invite(
    body: AcceptInviteRequest,
    request: Request,
    db: AsyncSession = Depends(get_session),
):
    ua, ip = _client_meta(request)
    return await AuthService(db).accept_invite(body, user_agent=ua, ip_address=ip)
