"""Application settings, read once from environment variables (Secrets never live in Git)."""

from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "production"
    database_url: str = "postgresql+asyncpg://quiz:quiz@localhost:5432/quiz"
    jwt_secret: str = Field(
        validation_alias=AliasChoices("JWT_SECRET", "JWT_SECRET_KEY")
    )
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 7
    invitation_expire_days: int = 7
    password_reset_hours: int = 24
    upload_dir: str = "/data/uploads"
    max_upload_bytes: int = 25 * 1024 * 1024
    rate_limit_per_minute: int = 60
    ai_rate_limit_per_minute: int = 10
    ai_daily_tokens_per_user: int = 2_000_000  # 0 = no daily limit
    llm_prices: dict[str, tuple[float, float]] = {}  # model -> USD per 1M input and output tokens
    cors_origin: str | None = None
    cors_origins: str | None = None
    frontend_url: str = "http://localhost:5173"

    # Optional SMTP settings for invitation emails (disabled when unset)
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_use_tls: bool = True
    smtp_timeout_seconds: int = 10
    # Email over HTTPS, for networks that block the mail ports. Used instead of SMTP when the key is set.
    email_api_provider: Literal["brevo", "resend"] = "brevo"
    email_api_key: str | None = None

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_username and self.smtp_password)

    @property
    def is_local_dev(self) -> bool:
        return self.environment.strip().lower() in {"dev", "development", "local"}

    def parsed_cors_origins(self) -> list[str]:
        """Resolve allowed CORS origins with backward-compatible precedence.

        1. Explicit ``CORS_ORIGINS`` (comma-separated) takes precedence.
        2. If ``CORS_ORIGINS`` is unset, fall back to legacy ``CORS_ORIGIN``.
        3. If neither is configured, default to local Vite/Next dev origins.
        Wildcard origins (``*``) are rejected after normalization.
        """
        default_origins = ["http://localhost:5173", "http://localhost:3000"]
        if self.cors_origins is not None and self.cors_origins.strip():
            raw = self.cors_origins
        elif self.cors_origin is not None and self.cors_origin.strip():
            raw = self.cors_origin
        else:
            return list(default_origins)

        origins: list[str] = []
        for item in raw.split(","):
            origin = item.strip().rstrip("/")
            if not origin:
                continue
            if origin == "*" or "*" in origin:
                raise ValueError(
                    f"Wildcard CORS origin {origin!r} is not allowed with credentials enabled."
                )
            if origin not in origins:
                origins.append(origin)

        if not origins:
            return list(default_origins)
        return origins


settings = Settings()  # type: ignore[call-arg]
