from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ConversationCreate(BaseModel):
    title: str | None = None


class ConversationOut(BaseModel):
    id: UUID
    course_id: UUID
    user_id: UUID
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CitationOut(BaseModel):
    rank: int
    chunk_id: UUID | None
    snippet: str

    model_config = ConfigDict(from_attributes=True)


class MessageOut(BaseModel):
    id: UUID
    conversation_id: UUID
    role: str
    content: str
    grounded: bool | None
    guardrail_flags: dict | None
    input_tokens: int | None
    output_tokens: int | None
    created_at: datetime
    citations: list[CitationOut] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ConversationDetail(ConversationOut):
    messages: list[MessageOut] = Field(default_factory=list)


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def validate_content(self):
        if not self.content.strip():
            raise ValueError("Message content cannot be blank.")
        return self
