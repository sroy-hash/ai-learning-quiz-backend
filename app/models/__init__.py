"""Importing this package registers every model on Base.metadata (Alembic autogenerate relies on it)."""

from app.models import accounts, assignments, content, platform, quizzes, tutor  # noqa: F401
from app.models.base import Base

__all__ = ["Base"]
