"""Application settings, read once from environment variables (Secrets never live in Git)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://quiz:quiz@localhost:5432/quiz"
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 7
    upload_dir: str = "/data/uploads"
    max_upload_bytes: int = 25 * 1024 * 1024
    rate_limit_per_minute: int = 60
    ai_rate_limit_per_minute: int = 10
    cors_origin: str = "http://localhost:5173"


settings = Settings()  # type: ignore[call-arg]
