import uuid

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.rate_limit import get_client_key, rate_limit_dependency
from app.core.rbac import CurrentUser, require_admin, require_any_role
from app.db.dependencies import get_db
from app.schemas.auth import (
    AcceptInviteRequest,
    AuthResponse,
    LoginRequest,
    MeResponse,
    RefreshRequest,
    RoleUpdateRequest,
    SignupRequest,
    UserAuthOut,
)
from app.services import auth_service, invitation_service


router = APIRouter(tags=["Auth"])

_auth_rate_limit = rate_limit_dependency(
    "auth",
    lambda: settings.RATE_LIMIT_AUTH_PER_MINUTE,
)
_invite_accept_rate_limit = rate_limit_dependency(
    "invite_accept",
    lambda: settings.RATE_LIMIT_INVITE_PER_MINUTE,
)


def _extract_client_meta(request: Request) -> tuple[str | None, str | None]:
    user_agent = request.headers.get("user-agent")
    ip_address = get_client_key(request)
    if ip_address == "unknown":
        ip_address = None
    return user_agent, ip_address


@router.post(
    "/auth/signup",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_auth_rate_limit)],
)
async def signup(
    data: SignupRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    user_agent, ip_address = _extract_client_meta(request)
    return await auth_service.signup_user(
        db,
        data,
        user_agent=user_agent,
        ip_address=ip_address,
    )


@router.post(
    "/auth/login",
    response_model=AuthResponse,
    dependencies=[Depends(_auth_rate_limit)],
)
async def login(
    data: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    user_agent, ip_address = _extract_client_meta(request)
    return await auth_service.login_user(
        db,
        data,
        user_agent=user_agent,
        ip_address=ip_address,
    )


@router.post(
    "/auth/refresh",
    response_model=AuthResponse,
    dependencies=[Depends(_auth_rate_limit)],
)
async def refresh_token(
    data: RefreshRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    user_agent, ip_address = _extract_client_meta(request)
    return await auth_service.refresh_access_token(
        db,
        data,
        user_agent=user_agent,
        ip_address=ip_address,
    )


@router.post(
    "/auth/logout",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def logout(
    data: RefreshRequest,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    await auth_service.logout_user(db, data, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/auth/me", response_model=MeResponse)
async def get_me(
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_any_role),
):
    return await auth_service.get_current_user_profile(db, current_user)


@router.post(
    "/auth/accept-invite",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_invite_accept_rate_limit)],
)
async def accept_invite(
    data: AcceptInviteRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    user_agent, ip_address = _extract_client_meta(request)
    return await invitation_service.accept_invitation(
        db,
        data,
        user_agent=user_agent,
        ip_address=ip_address,
    )


@router.patch("/users/{user_id}/role", response_model=UserAuthOut, tags=["Roles"])
async def change_user_role(
    user_id: uuid.UUID,
    data: RoleUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_admin),
):
    return await auth_service.update_user_role(db, user_id, data, current_user)
