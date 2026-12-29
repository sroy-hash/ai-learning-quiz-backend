"""
Central settings for the shared llm module.
Everything in this file is read from environment variables (or a local
.env file) exactly once, at import time. Every adapter and every caller
imports `settings` from here instead of reading os.environ directly —
that's what keeps "one place to change a default" true.
"""
from __future__ import annotations

from pydantic import PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMSettings(BaseSettings):
   model_config = SettingsConfigDict(env_file=".env", extra="ignore")
   # --- Provider selection -------------------------------------------------
   # Matches the AI Team Guide's shared settings table.
   llm_provider: str = "azure_openai"
   embedding_provider: str | None = None  # defaults to llm_provider if unset
   judge_provider: str | None = None      # defaults to llm_provider if unset
   # --- Model names (these are *model* names used in prompts/logging; for
   # Azure OpenAI the actual routing uses *deployment* names, below) --------
   chat_model: str = "gpt-4o-mini"
   judge_model: str | None = None  # defaults to chat_model if unset
   embedding_model: str = "text-embedding-3-small"
   # --- Ingestion / retrieval tuning (AI1 needs chunk_tokens/overlap now;
   # the rest are here so nobody re-reads env vars ad hoc later) -----------
   chunk_tokens: int = 800
   chunk_overlap: int = 120
   retrieve_top_k: int = 20
   context_top_n: int = 5
   rrf_k: int = 60
   # One small AI call per part of an uploaded file. None = on, except for a local Ollama
   # model, where it would add many minutes to every upload.
   upload_ai_injection_check: bool | None = None
   # The tutor sums up messages older than the last 6 (one extra AI call per question).
   tutor_summarize_history: bool = True
   # --- Azure OpenAI specifics ----------------------------------------------
   # Azure routes by "deployment name", which you choose when you deploy a
   # model in Azure AI Studio — it may or may not match the model name above.
   azure_openai_endpoint: str = ""
   azure_openai_api_key: str = ""
   azure_openai_api_version: str = "2024-10-21"
   azure_openai_chat_deployment: str = ""
   azure_openai_embedding_deployment: str = ""
   # --- OpenAI specifics ----------------------------------------------------
   openai_api_key: str = ""
   # Other services speak the same protocol. Google Gemini, for example:
   # OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/  CHAT_MODEL=gemini-2.5-flash
   # EMBEDDING_MODEL=gemini-embedding-001  EMBEDDING_DIMENSIONS=1536
   openai_base_url: str = ""
   # Only for models that do not give the database's 1536 numbers by themselves.
   embedding_dimensions: PositiveInt | None = None
   # --- Anthropic specifics -------------------------------------------------
   anthropic_api_key: str = ""
   anthropic_base_url: str = "https://api.anthropic.com"
   anthropic_api_version: str = "2023-06-01"
   anthropic_max_tokens: int = 2048
   # --- Ollama specifics ------------------------------------------------
   # Ollama runs locally (or on a team server); there's no API key, just
   # the URL of the running Ollama instance.
   ollama_host: str = "http://localhost:11434"
   ollama_num_predict: int = 1024
   ollama_num_ctx: PositiveInt | None = None
   ollama_keep_alive: str | int | None = None
   ollama_embed_keep_alive: str | int | None = None
   ollama_embedding_dimensions: PositiveInt | None = None
   # Requests at the same time while a quiz is written and checked. None = 4, or 1 for a local Ollama
   # model, where they would only wait for each other.
   ai_parallel_calls: PositiveInt | None = None
   # --- Request timeouts ------------------------------------------------
   request_timeout_seconds: float = 120.0
   @property
   def upload_check_enabled(self) -> bool:
       if self.upload_ai_injection_check is None:
           return self.llm_provider != "ollama"
       return self.upload_ai_injection_check
   @property
   def effective_judge_model(self) -> str:
       return self.judge_model or self.chat_model
   @property
   def effective_embedding_provider(self) -> str:
       return self.embedding_provider or self.llm_provider
   @property
   def effective_judge_provider(self) -> str:
       return self.judge_provider or self.llm_provider

settings = LLMSettings()