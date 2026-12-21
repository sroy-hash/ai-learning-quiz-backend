import logging
import time
from uuid import UUID
from typing import TypeVar
from pydantic import BaseModel

from app.ai.llm import ChatMessage, StructuredOutputError, chat, embed

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class QuizLLMAdapter:

    def __init__(self, course_id: UUID):
        self.course_id = course_id

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T]
    ) -> T:
        start = time.perf_counter()
        result = await chat(
            messages=[
                ChatMessage(
                    role="user",
                    content=prompt
                )
            ],
            response_model=schema,
            caller="quiz_generation",
            course_id=str(self.course_id)
        )
        logger.info(
            "quiz_llm_call schema=%s elapsed=%.2fs prompt_tokens=%d completion_tokens=%d",
            schema.__name__,
            time.perf_counter() - start,
            getattr(result, "prompt_tokens", 0),
            getattr(result, "completion_tokens", 0),
        )

        if result.parsed is None:
            raise StructuredOutputError(
                "LLM returned no structured output",
                code="structured_output_missing",
            )

        return schema.model_validate(result.parsed)

    async def embed(
        self,
        texts: list[str]
    ) -> list[list[float]]:

        result = await embed(
            texts,
            caller="quiz_generation",
            course_id=str(self.course_id)
        )

        return result.vectors
