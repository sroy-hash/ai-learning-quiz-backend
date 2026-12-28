import logging
import time
from typing import TypeVar
from uuid import UUID

from pydantic import BaseModel

from app.ai.llm import ChatMessage, StructuredOutputError, chat, embed

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class QuizLLMAdapter:

    def __init__(self, course_id: UUID):
        self.course_id = course_id
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.generation_calls = 0
        self.embedding_calls = 0

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        temperature: float = 0.0,
    ) -> T:
        start = time.perf_counter()
        self.generation_calls += 1
        result = await chat(
            messages=[
                ChatMessage(
                    role="user",
                    content=prompt
                )
            ],
            response_model=schema,
            temperature=temperature,
            caller="quiz_generation",
            course_id=str(self.course_id)
        )
        p_tok = int(getattr(result, "prompt_tokens", 0) or 0)
        c_tok = int(getattr(result, "completion_tokens", 0) or 0)
        self.prompt_tokens += p_tok
        self.completion_tokens += c_tok
        logger.info(
            "quiz_llm_call schema=%s elapsed=%.2fs prompt_tokens=%d completion_tokens=%d",
            schema.__name__,
            time.perf_counter() - start,
            p_tok,
            c_tok,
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
        self.embedding_calls += 1
        result = await embed(
            texts,
            caller="quiz_generation",
            course_id=str(self.course_id)
        )

        return result.vectors
