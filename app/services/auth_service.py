import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import conflict, forbidden, not_found, unauthorized
from app.core.rbac import CurrentUser
from app.core.security import create_access_token, hash_password, verify_password
from app.repositories.user_repository import (
    count_active_admins,
    create_user,
    get_user_by_email,
    get_user_by_id,
    set_user_role,
    update_last_login,
)
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    RoleUpdateRequest,
    SignupRequest,
    UserAuthOut,
)


async def signup_user(db: AsyncSession, data: SignupRequest) -> AuthResponse:
    """Register a new learner account. Never allows client-chosen elevated roles."""
    existing = await get_user_by_email(db, data.email)
    if existing is not None:
        raise conflict("An account with this email already exists.")

    hashed = hash_password(data.password)
    try:
        user = await create_user(
            db=db,
            full_name=data.full_name,
            email=data.email,
            password_hash=hashed,
            role="learner",  # Always forced to learner during signup
        )
    except IntegrityError as error:
        await db.rollback()
        raise conflict("An account with this email already exists.") from error

    token = create_access_token(user_id=user.id, role=user.role)
    return AuthResponse(
        access_token=token,
        token_type="bearer",
        user=UserAuthOut.model_validate(user),
    )


async def login_user(db: AsyncSession, data: LoginRequest) -> AuthResponse:
    """Authenticate an existing user with email + password and issue a Bearer JWT."""
    user = await get_user_by_email(db, data.email)
    if user is None or not verify_password(data.password, user.password_hash):
        raise unauthorized("Invalid email or password.")

    if not user.is_active:
        raise forbidden("This account is inactive.")

    user = await update_last_login(db, user)
    token = create_access_token(user_id=user.id, role=user.role)
    return AuthResponse(
        access_token=token,
        token_type="bearer",
        user=UserAuthOut.model_validate(user),
    )


async def update_user_role(
    db: AsyncSession,
    target_user_id: uuid.UUID,
    data: RoleUpdateRequest,
    current_user: CurrentUser,
) -> UserAuthOut:
    """
    Update a user's role with strict server-side hierarchy checks:
    - Admin can promote/demote between learner, trainer, and admin.
    - Admin CANNOT assign the super_admin role or modify a super_admin.
    - Only super_admin can assign or change the super_admin role.
    - Trainers and learners are blocked by require_admin (403).
    """
    target = await get_user_by_id(db, target_user_id)
    if target is None:
        raise not_found("User not found.")

    new_role = data.role
    if new_role == "super_admin" and current_user.role != "super_admin":
        raise forbidden("Only super_admin can assign the super_admin role.")

    if target.role == "super_admin" and current_user.role != "super_admin":
        raise forbidden("Only super_admin can modify a super_admin account's role.")

    # Prevent removing the last active admin / super_admin
    if target.role in ("super_admin", "admin") and new_role not in ("super_admin", "admin"):
        active_admins = await count_active_admins(db)
        if active_admins <= 1:
            raise conflict("Cannot demote the last active admin.")

    updated = await set_user_role(db, target, new_role)
    return UserAuthOut.model_validate(updated)
