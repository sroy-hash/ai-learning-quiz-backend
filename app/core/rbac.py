import uuid

from fastapi import Depends
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    ADMIN_ROLES,
    ALL_ROLES,
    STAFF_ROLES,
    CurrentUser,
    get_current_user,
    require_roles,
)
from app.core.errors import not_found
from app.models.reference import Course, Enrollment


# Centralized reusable RBAC route dependencies (reusing existing role system)
require_authenticated = Depends(get_current_user)
require_super_admin = require_roles("super_admin")  # allows: super_admin ONLY
require_admin = require_roles("admin")              # allows: super_admin, admin
require_staff = require_roles("admin", "trainer")   # allows: super_admin, admin, trainer
require_learner = require_roles("learner")          # allows: learner only
require_any_role = require_roles("admin", "trainer", "learner")  # all 4 roles


async def get_accessible_course_ids_for_user(
    db: AsyncSession,
    current_user: CurrentUser,
) -> set[uuid.UUID] | None:
    """
    Return the set of course UUIDs visible to current_user, or None for
    unrestricted access (super_admin / admin).

    - super_admin / admin: None (all courses)
    - trainer: courses created by the trainer OR where trainer is enrolled
    - learner: courses where learner is enrolled
    """
    if current_user.is_admin:
        return None

    enrolled_res = await db.execute(
        select(Enrollment.course_id).where(Enrollment.user_id == current_user.id)
    )
    course_ids = {row[0] for row in enrolled_res.all()}

    if current_user.role == "trainer":
        owned_res = await db.execute(
            select(Course.id).where(Course.created_by == current_user.id)
        )
        course_ids.update(row[0] for row in owned_res.all())

    return course_ids


async def can_access_course(
    db: AsyncSession,
    course_id: uuid.UUID,
    current_user: CurrentUser,
    require_exists: bool = True,
) -> bool:
    """
    Check whether current_user is authorized to access course_id.
    Uses existing DB relationships only (courses.created_by and enrollments).
    """
    course_res = await db.execute(
        select(Course.id, Course.created_by).where(Course.id == course_id)
    )
    course_row = course_res.one_or_none()
    if course_row is None:
        return False if require_exists else False

    if current_user.is_admin:
        return True

    _cid, created_by = course_row
    if current_user.role == "trainer" and created_by == current_user.id:
        return True

    enr_res = await db.execute(
        select(Enrollment.id).where(
            Enrollment.course_id == course_id,
            Enrollment.user_id == current_user.id,
        )
    )
    return enr_res.scalar_one_or_none() is not None


async def ensure_course_access(
    db: AsyncSession,
    course_id: uuid.UUID,
    current_user: CurrentUser,
    message: str = "Course not found.",
) -> None:
    """
    Raise 404 (avoiding ID probing per PDF security rules) if the course
    does not exist or is outside the user's permitted scope.
    """
    allowed = await can_access_course(db, course_id, current_user)
    if not allowed:
        raise not_found(message)


def build_course_scope_condition(user: CurrentUser):
    """Return a SQLAlchemy filter condition matching courses visible to user (for trainers/learners)."""
    enrolled_subq = select(Enrollment.course_id).where(Enrollment.user_id == user.id)
    if user.is_admin:
        return None
    if user.role == "trainer":
        return or_(Course.created_by == user.id, Course.id.in_(enrolled_subq))
    return Course.id.in_(enrolled_subq)


__all__ = [
    "ADMIN_ROLES",
    "ALL_ROLES",
    "STAFF_ROLES",
    "CurrentUser",
    "build_course_scope_condition",
    "can_access_course",
    "ensure_course_access",
    "get_accessible_course_ids_for_user",
    "get_current_user",
    "require_admin",
    "require_any_role",
    "require_authenticated",
    "require_learner",
    "require_roles",
    "require_staff",
    "require_super_admin",
]
