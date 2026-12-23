from __future__ import annotations
from pydantic import BaseModel
from ..base import LLMAdapter
from ..schemas import ChatMessage, ChatResult, EmbeddingResult

class _NotImplementedAdapter(LLMAdapter):
   """
   Placeholder so LLM_PROVIDER can be switched in config without the rest
   of the module needing to change. Fill one of these in for real only if
   the team decides it needs a second provider — Azure OpenAI is the
   default and the only one that has to work for the demo.
   """
   name = "stub"
   async def chat(self, messages, *, model, response_model=None, temperature=0.0) -> ChatResult:
       raise NotImplementedError(
           f"The '{self.name}' adapter isn't implemented yet. "
           "Set LLM_PROVIDER=azure_openai in .env, or implement this adapter."
       )
   async def embed(self, texts, *, model) -> EmbeddingResult:
       raise NotImplementedError(
           f"The '{self.name}' adapter isn't implemented yet. "
           "Set LLM_PROVIDER=azure_openai in .env, or implement this adapter."
       )

class OpenAIAdapter(_NotImplementedAdapter):
   name = "openai"

class AnthropicAdapter(_NotImplementedAdapter):
   name = "anthropic"