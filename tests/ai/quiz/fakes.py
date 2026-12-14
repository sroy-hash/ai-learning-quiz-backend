from uuid import UUID, uuid4
from typing import TypeVar
from pydantic import BaseModel
from app.ai.quiz.schemas import GeneratedQuiz

from app.ai.quiz.dependencies import SourceChunk


class FakeRetriever:

    async def get_topic_chunks(
        self,
        org_id: UUID,
        course_id: UUID,
        topic_ids: list[UUID]
    ) -> list[SourceChunk]:

        chunks = []

        for topic_id in topic_ids:

            chunk = SourceChunk(
                chunk_id=uuid4(),
                topic_id=topic_id,
                document_name="Python Basics.pdf",
                page_number=5,
                content=(
                    "Python lists are mutable. "
                    "Tuples are immutable. "
                    "Dictionaries store key-value pairs."
                )
            )

            chunks.append(chunk)

        return chunks


T = TypeVar("T", bound=BaseModel)


class FakeLLMClient:

    def __init__(self, response: dict):
        self.response = response

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T]
    ) -> T:

        return schema.model_validate(self.response)

    async def embed(
        self,
        texts: list[str]
    ) -> list[list[float]]:

        return [
            [1.0, 0.0, 0.0]
            for text in texts
        ]


class FakeQuizRepository:

    def __init__(self):
        self.quizzes = {}

    async def get_existing_question_embeddings(
        self,
        org_id: UUID,
        course_id: UUID
    ) -> list[list[float]]:

        embeddings = []

        for record in self.quizzes.values():

            if (
                record["org_id"] == org_id
                and record["course_id"] == course_id
            ):
                embeddings.extend(record["embeddings"])

        return embeddings

    async def save_quiz(
        self,
        org_id: UUID,
        course_id: UUID,
        created_by: UUID,
        difficulty: str,
        quiz: GeneratedQuiz,
        embeddings: list[list[float]]
    ) -> UUID:

        quiz_id = uuid4()

        self.quizzes[quiz_id] = {
            "org_id": org_id,
            "course_id": course_id,
            "created_by": created_by,
            "difficulty": difficulty,
            "status": "draft",
            "quiz": quiz,
            "embeddings": embeddings
        }

        return quiz_id