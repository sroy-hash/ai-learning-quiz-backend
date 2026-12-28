"""Start the MCP server over stdio, for a desktop AI client on this computer.

    MCP_USER_EMAIL=... MCP_USER_PASSWORD=... python -m scripts.mcp_server

It signs in as a normal account of the platform and may use only the courses of that account.
Practice questions are returned to the client and not saved.
"""

import asyncio
import os
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select

from app.ai.llm import embed
from app.ai.mcp_server.backend_adapters import SQLCourseTopicsRepository, SQLPublishedQuizRepository
from app.ai.mcp_server.contracts import MCPDependencies, MCPPrincipal
from app.ai.mcp_server.server import build_mcp_server
from app.ai.quiz.llm_adapter import QuizLLMAdapter
from app.ai.quiz.quality import LLMModuleQuizJudge
from app.ai.quiz.schemas import GeneratedQuiz
from app.ai.retrieval import HybridRetriever
from app.ai.retrieval.adapters import LLMModuleEmbeddingAdapter
from app.core.database import SessionFactory
from app.core.security import verify_password
from app.core.usage_context import usage_user_id
from app.models.accounts import User
from app.models.content import Course
from app.repositories.courses import courses_query
from app.services.job_handlers import _SessionChunkRepository, _SessionTopicRetriever
from app.services.usage import flush_usage, install_usage_sink

NO_COURSE: Any = ""  # the tools work on every course of the account, so usage is booked on the user only


async def sign_in(email: str, password: str) -> MCPPrincipal:
    async with SessionFactory() as session:
        user = await session.scalar(select(User).where(User.email == email.strip().lower()))
        if user is None or not user.is_active or not verify_password(user.password_hash, password):
            raise SystemExit("MCP: wrong MCP_USER_EMAIL or MCP_USER_PASSWORD.")
        if user.role == "learner":
            rows = await session.scalars(courses_query(learner_id=user.id))
        elif user.role == "trainer":
            rows = await session.scalars(courses_query(owner_id=user.id))
        else:
            rows = await session.scalars(select(Course))
        return MCPPrincipal(user_id=user.id, role=user.role, allowed_course_ids=frozenset(c.id for c in rows))


class PublishedQuizzes:
    async def list_published_quizzes(self, *, course_id: UUID):
        async with SessionFactory() as session:
            return await SQLPublishedQuizRepository(session).list_published_quizzes(course_id=course_id)


class CourseTopics:
    async def list_topics(self, *, course_id: UUID):
        async with SessionFactory() as session:
            return await SQLCourseTopicsRepository(session).list_topics(course_id=course_id)


class NotSaved:
    """Keeps the practice questions of this session in memory only."""

    def __init__(self) -> None:
        self.quizzes: dict[UUID, dict] = {}

    async def get_existing_question_embeddings(self, course_id: UUID) -> list[list[float]]:
        return []

    async def save_quiz(self, course_id: UUID, created_by: UUID, difficulty: str, quiz: GeneratedQuiz, embeddings):
        quiz_id = uuid4()
        self.quizzes[quiz_id] = {"quiz": quiz}
        return quiz_id


async def run() -> None:
    principal = await sign_in(os.environ.get("MCP_USER_EMAIL", ""), os.environ.get("MCP_USER_PASSWORD", ""))
    usage_user_id.set(principal.user_id)
    install_usage_sink()
    server = build_mcp_server(
        MCPDependencies(
            principal=principal,
            retriever=HybridRetriever(
                _SessionChunkRepository(SessionFactory), LLMModuleEmbeddingAdapter(embed, caller="retrieval")
            ),
            topic_retriever=_SessionTopicRetriever(SessionFactory),
            quiz_listing_repo=PublishedQuizzes(),
            topics_repo=CourseTopics(),
            quiz_llm=QuizLLMAdapter(NO_COURSE),
            quiz_repository=NotSaved(),
            quiz_semantic_judge=LLMModuleQuizJudge(NO_COURSE),
        )
    )
    try:
        await server.run_stdio_async()
    finally:
        await flush_usage()


if __name__ == "__main__":
    asyncio.run(run())
