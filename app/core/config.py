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
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    def parsed_cors_origins(self) -> list[str]:
        """Return explicit, deduplicated CORS origins; never allow wildcard '*'."""
        raw = self.cors_origins if self.cors_origins.strip() else self.cors_origin
        origins: list[str] = []
        for item in raw.split(","):
            origin = item.strip().rstrip("/")
            if not origin or origin == "*":
                continue
            if origin not in origins:
                origins.append(origin)
        if not origins and self.cors_origin.strip() and self.cors_origin.strip() != "*":
            origins.append(self.cors_origin.strip().rstrip("/"))
        return origins


settings = Settings()  # type: ignore[call-arg]
