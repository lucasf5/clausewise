from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="CLAUSEWISE_", extra="ignore")

    database_url: str = "postgresql+asyncpg://clausewise:clausewise@localhost:5432/clausewise"
    jwt_secret: SecretStr = SecretStr("change-me")
    jwt_ttl_minutes: int = 720
    max_upload_bytes: int = 10 * 1024 * 1024
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    answerer: Literal["extractive", "openai"] = "extractive"
    openai_api_key: SecretStr | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    worker_poll_seconds: float = 1.0
    worker_max_attempts: int = 3


@lru_cache
def get_settings() -> Settings:
    return Settings()
