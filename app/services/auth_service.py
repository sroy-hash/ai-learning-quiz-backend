import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import AppError, conflict, forbidden, not_found, unauthorized
from app.core.rbac import CurrentUser
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    normalize_ip_address,
    verify_password,
)
from app.models.reference import User
from app.repositories.auth_token_repository import (
    create_refresh_token,
    get_refresh_token_by_hash,
    revoke_refresh_token,
    revoke_token_family,
)
from app.repositories.organization_repository import (
    get_organization_by_id,
    get_organization_by_name,
)
from app.repositories.user_repository import (
    count_active_admins,
    count_active_super_admins,
    create_user,
    get_user_by_email,
    get_user_by_id,
    set_user_role,
    update_last_login,
)
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    MeResponse,
    OrganizationSummary,
    RefreshRequest,
    RoleUpdateRequest,
    SignupRequest,
    UserAuthOut,
)


logger = logging.getLogger(__name__)


async def resolve_default_organization(db: AsyncSession):
    """
    Dynamically look up the default organisation ('Nisum') by name.
    Never hardcodes UUIDs and never creates duplicate organisations.
    """
    org = await get_organization_by_name(db, settings.DEFAULT_ORGANIZATION_NAME)
    if org is None:
        logger.error(
            "Default organization '%s' was not found in organizations table.",
            settings.DEFAULT_ORGANIZATION_NAME,
        )
        raise AppError(
            500,
            "configuration_error",
            f"Default organization '{settings.DEFAULT_ORGANIZATION_NAME}' is not configured.",
        )
    return org


async def issue_token_pair(
    db: AsyncSession,
    user: User,
    family_id: uuid.UUID | None = None,
    user_agent: str | None = None,
    ip_address: str | None = None,
    commit: bool = True,
) -> tuple[str, str, uuid.UUID]:
    """Create a Bearer JWT access token and a hashed rotating refresh token."""
    access_token = create_access_token(
        user_id=user.id,
        role=user.role,
        org_id=user.organisation,
    )
    raw_refresh = generate_opaque_token(32)
    refresh_hash = hash_token(raw_refresh)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    effective_family_id = family_id or uuid.uuid4()

    token_row = await create_refresh_token(
        db=db,
        user_id=user.id,
        family_id=effective_family_id,
        token_hash=refresh_hash,
        expires_at=expires_at,
        user_agent=user_agent,
        ip_address=normalize_ip_address(ip_address),
        commit=commit,
    )
    return access_token, raw_refresh, token_row.id


def _build_auth_response(
    access_token: str,
    refresh_token: str,
    user: User,
) -> AuthResponse:
    return AuthResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserAuthOut.model_validate(user),
    )


async def signup_user(
    db: AsyncSession,
    data: SignupRequest,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> AuthResponse:
    """Register a new learner account linked to the default Nisum organisation."""
    existing = await get_user_by_email(db, data.email)
    if existing is not None:
        raise conflict("An account with this email already exists.")

    default_org = await resolve_default_organization(db)
    hashed = hash_password(data.password)
    try:
        user = await create_user(
            db=db,
            full_name=data.full_name,
            email=data.email,
            password_hash=hashed,
            organisation=default_org.id,
            role="learner",  # Always forced to learner during signup
            commit=False,
        )
        access_token, raw_refresh, _token_id = await issue_token_pair(
            db=db,
            user=user,
            user_agent=user_agent,
            ip_address=ip_address,
            commit=True,
        )
    except IntegrityError as error:
        await db.rollback()
        raise conflict("An account with this email already exists.") from error

    return _build_auth_response(access_token, raw_refresh, user)


async def login_user(
    db: AsyncSession,
    data: LoginRequest,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> AuthResponse:
    """Authenticate an existing user with email + password and issue access + refresh tokens."""
    user = await get_user_by_email(db, data.email)
    if user is None or not verify_password(data.password, user.password_hash):
        raise unauthorized("Invalid email or password.")

    if not user.is_active:
        raise forbidden("This account is inactive.")

    user = await update_last_login(db, user)
    access_token, raw_refresh, _token_id = await issue_token_pair(
        db=db,
        user=user,
        user_agent=user_agent,
        ip_address=ip_address,
        commit=True,
    )
    return _build_auth_response(access_token, raw_refresh, user)


async def refresh_access_token(
    db: AsyncSession,
    data: RefreshRequest,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> AuthResponse:
    """
    Validate and rotate a refresh token atomically.
    - Detects reuse of previously rotated tokens and revokes the entire token family.
    - Rejects expired, revoked, invalid tokens and inactive/deleted users.
    """
    now = datetime.now(timezone.utc)
    token_hash = hash_token(data.refresh_token)
    stored = await get_refresh_token_by_hash(db, token_hash, for_update=True)

    if stored is None:
        raise unauthorized("Invalid refresh token.")

    if stored.revoked_at is not None:
        if stored.replaced_by is not None:
            # Refresh token reuse detected: revoke the entire family to protect the user session
            logger.warning(
                "Refresh token reuse detected for user_id=%s family_id=%s. Revoking family.",
                stored.user_id,
                stored.family_id,
            )
            await revoke_token_family(db, stored.family_id, revoked_at=now, commit=True)
            raise unauthorized("Refresh token reuse detected. Session has been revoked.")
        raise unauthorized("Refresh token has been revoked.")

    if stored.expires_at <= now:
        await revoke_refresh_token(db, stored, revoked_at=now, commit=True)
        raise unauthorized("Refresh token has expired.")

    user = await get_user_by_id(db, stored.user_id)
    if user is None or not user.is_active:
        await revoke_token_family(db, stored.family_id, revoked_at=now, commit=True)
        raise unauthorized("User account is not found or inactive.")

    access_token, new_raw_refresh, new_token_id = await issue_token_pair(
        db=db,
        user=user,
        family_id=stored.family_id,
        user_agent=user_agent,
        ip_address=ip_address,
        commit=False,
    )
    await revoke_refresh_token(
        db=db,
        token=stored,
        revoked_at=now,
        replaced_by=new_token_id,
        commit=False,
    )
    await db.commit()
    return _build_auth_response(access_token, new_raw_refresh, user)


async def logout_user(
    db: AsyncSession,
    data: RefreshRequest,
    current_user: CurrentUser,
) -> None:
    """
    Revoke the caller's refresh token family.
    Safely handles invalid, already-revoked, or foreign tokens without leaking state.
    """
    token_hash = hash_token(data.refresh_token)
    stored = await get_refresh_token_by_hash(db, token_hash, for_update=True)
    if stored is None or stored.user_id != current_user.id:
        return

    now = datetime.now(timezone.utc)
    if stored.revoked_at is None:
        await revoke_token_family(db, stored.family_id, revoked_at=now, commit=True)


async def get_current_user_profile(
    db: AsyncSession,
    current_user: CurrentUser,
) -> MeResponse:
    """Return the authenticated user's profile and linked organisation summary."""
    user = await get_user_by_id(db, current_user.id)
    if user is None or not user.is_active:
        raise unauthorized("User account is not found or inactive.")

    org = await get_organization_by_id(db, user.organisation)
    org_summary = OrganizationSummary.model_validate(org) if org is not None else None

    return MeResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        organisation=org_summary,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
    )


async def update_user_role(
    db: AsyncSession,
    target_user_id: uuid.UUID,
    data: RoleUpdateRequest,
    current_user: CurrentUser,
) -> UserAuthOut:
    """
    Update a user's role with strict server-side hierarchy and organisation checks:
    - Users cannot change their own role.
    - Super Admin can manage platform roles across organisations (incl. admin/super_admin).
    - Admin can assign/modify ONLY trainer and learner roles within their own organisation.
    - Admin cannot assign or modify admin or super_admin accounts.
    - Protects the last active super_admin and last active admin from demotion.
    """
    if target_user_id == current_user.id:
        raise forbidden("Users cannot change their own role.")

    target = await get_user_by_id(db, target_user_id)
    if target is None:
        raise not_found("User not found.")

    if not current_user.is_super_admin and target.organisation != current_user.organisation:
        raise not_found("User not found.")

    new_role = data.role
    if not current_user.is_super_admin:
        if new_role in ("super_admin", "admin"):
            raise forbidden("Only super_admin can assign the admin or super_admin role.")
        if target.role in ("super_admin", "admin"):
            raise forbidden("Only super_admin can modify an admin or super_admin account's role.")

    # Protect the last active super_admin
    if target.role == "super_admin" and new_role != "super_admin":
        active_super_admins = await count_active_super_admins(db)
        if active_super_admins <= 1:
            raise conflict("Cannot demote the last active super_admin.")

    # Protect the last active admin / super_admin
    if target.role in ("super_admin", "admin") and new_role not in ("super_admin", "admin"):
        active_admins = await count_active_admins(db)
        if active_admins <= 1:
            raise conflict("Cannot demote the last active admin.")

    updated = await set_user_role(db, target, new_role)
    return UserAuthOut.model_validate(updated)
