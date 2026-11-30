from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "CLARA API"
    environment: str = "development"
    database_url: str = "postgresql+psycopg://clara_app:change-this-local-password@localhost:5432/clara"
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str | None = None
    redis_url: str = "redis://localhost:6379/0"
    processing_queue_name: str = "clara:processing:jobs"
    max_processing_input_characters: int = 200000
    secret_key: str = "dev-only-change-this-secret-before-use"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 7

    # All CLARA inference uses the Anthropic Claude Messages API.
    claude_api_key: str | None = None
    claude_model: str | None = None
    claude_timeout_seconds: float = 180.0
    claude_max_tokens: int = 8192

    model_config = SettingsConfigDict(
        env_file="../.env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
