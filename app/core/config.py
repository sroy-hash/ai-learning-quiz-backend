from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "AI Learning & Quiz Platform API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "dev"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str

    SUPABASE_URL: str
    SUPABASE_SERVICE_ROLE_KEY: str

    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    # Optional JWT settings for authentication (provided by environment variables)
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Background worker settings
    WORKER_POLL_INTERVAL_SECONDS: int = 5
    JOB_STUCK_TIMEOUT_MINUTES: int = 10
    JOB_RETRY_BASE_DELAY_SECONDS: int = 10
    JOB_EXECUTION_TIMEOUT_SECONDS: int = 120

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
