from typing import Protocol, TypeVar
from uuid import UUID
from pydantic import BaseModel

from app.ai.quiz.schemas import GeneratedQuiz


T = TypeVar("T", bound=BaseModel)


class SourceChunk(BaseModel):
    chunk_id: UUID
    topic_id: UUID
    document_name: str
    page_number: int | None = None
    content: str


class QuizRetriever(Protocol):

    async def get_topic_chunks(
        self,
        org_id: UUID,
        course_id: UUID,
        topic_ids: list[UUID]
    ) -> list[SourceChunk]:
        ...


class LLMClient(Protocol):

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T]
    ) -> T:
        ...

    async def embed(
        self,
        texts: list[str]
    ) -> list[list[float]]:
        ...


class QuizRepository(Protocol):

    async def get_existing_question_embeddings(
        self,
        org_id: UUID,
        course_id: UUID
    ) -> list[list[float]]:
        ...

    async def save_quiz(
        self,
        org_id: UUID,
        course_id: UUID,
        created_by: UUID,
        difficulty: str,
        quiz: GeneratedQuiz,
        embeddings: list[list[float]]
    ) -> UUID:
        ...