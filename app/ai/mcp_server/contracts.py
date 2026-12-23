"""Dependency-injection and authorization contracts for the MCP server."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.ai.quiz.dependencies import LLMClient, QuizRepository, QuizRetriever
from app.ai.quiz.quality import QuizSemanticJudgeProtocol
from app.ai.retrieval.service import HybridRetriever


class MCPAuthorizationError(PermissionError):
    """Raised when an MCP request lacks a trusted principal or course access."""


class MCPPrincipal(BaseModel):
    """Trusted authenticated principal injected by the server host/auth layer.

    MCP tool callers never supply ``org_id`` or ``role`` directly — scoping is
    derived strictly from this principal.
    """

    model_config = ConfigDict(frozen=True)

    user_id: UUID
    org_id: UUID
    role: Literal["super_admin", "admin", "trainer", "learner"]
    allowed_course_ids: frozenset[UUID]

    def authorize_course(self, course_id: UUID) -> None:
        if self.role in {"super_admin", "admin"}:
            return
        if course_id not in self.allowed_course_ids:
            raise MCPAuthorizationError(
                f"Principal {self.user_id} is not authorized for course {course_id}."
            )

    @property
    def can_view_answer_keys(self) -> bool:
        return self.role in {"super_admin", "admin", "trainer"}


class PublishedQuizRepositoryProtocol(Protocol):
    """Read-only repository returning published quizzes without leaking answer keys."""

    async def list_published_quizzes(
        self,
        *,
        org_id: UUID,
        course_id: UUID,
    ) -> list[dict[str, Any]]: ...


class CourseTopicsRepositoryProtocol(Protocol):
    """Read-only repository returning course topic metadata."""

    async def list_topics(
        self,
        *,
        org_id: UUID,
        course_id: UUID,
    ) -> list[dict[str, Any]]: ...


@dataclass(frozen=True)
class MCPDependencies:
    """All injected dependencies required to construct an authorized MCP server."""

    principal: MCPPrincipal | None
    retriever: HybridRetriever
    topic_retriever: QuizRetriever
    quiz_listing_repo: PublishedQuizRepositoryProtocol
    topics_repo: CourseTopicsRepositoryProtocol
    quiz_llm: LLMClient
    quiz_repository: QuizRepository
    quiz_semantic_judge: QuizSemanticJudgeProtocol | None = None
