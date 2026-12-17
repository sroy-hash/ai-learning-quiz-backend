from uuid import UUID
from typing import TypeVar
from pydantic import BaseModel

from app.ai.llm import chat, embed, ChatMessage


T = TypeVar("T", bound=BaseModel)


class QuizLLMAdapter:

    def __init__(self, org_id: UUID):
        self.org_id = org_id

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T]
    ) -> T:

        result = await chat(
            messages=[
                ChatMessage(
                    role="user",
                    content=prompt
                )
            ],
            response_model=schema,
            caller="quiz_generation",
            org_id=str(self.org_id)
        )

        if result.parsed is None:
            raise ValueError(
                "LLM returned no structured output"
            )

        return schema.model_validate(result.parsed)

    async def embed(
        self,
        texts: list[str]
    ) -> list[list[float]]:

        result = await embed(
            texts,
            caller="quiz_generation",
            org_id=str(self.org_id)
        )

        return result.vectors
