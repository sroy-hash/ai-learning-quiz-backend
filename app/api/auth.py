import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, require_admin
from app.db.dependencies import get_db
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    RoleUpdateRequest,
    SignupRequest,
    UserAuthOut,
)
from app.services import auth_service


router = APIRouter(tags=["Auth"])


@router.post(
    "/auth/signup",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
async def signup(
    data: SignupRequest,
    db: AsyncSession = Depends(get_db),
):
    return await auth_service.signup_user(db, data)


@router.post("/auth/login", response_model=AuthResponse)
async def login(
    data: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    return await auth_service.login_user(db, data)


@router.patch("/users/{user_id}/role", response_model=UserAuthOut, tags=["Roles"])
async def change_user_role(
    user_id: uuid.UUID,
    data: RoleUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_admin),
):
    return await auth_service.update_user_role(db, user_id, data, current_user)
