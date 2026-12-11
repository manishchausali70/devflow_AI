from __future__ import annotations

from functools import lru_cache
from typing import Optional

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "sqlite:///./devflow.db"
    jwt_secret: str = "development-only-change-before-deploying"
    access_token_expire_minutes: int = 60
    frontend_origin: str = "http://localhost:3000"
    gemini_api_key: Optional[str] = None
    gemini_model: str = "gemini-3.5-flash-lite"
    execution_max_attempts: int = Field(default=2, ge=1, le=5)
    upload_dir: str = "./uploads"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @model_validator(mode="after")
    def validate_production_secret(self) -> "Settings":
        if self.app_env.lower() == "production" and (
            len(self.jwt_secret) < 32
            or self.jwt_secret == "development-only-change-before-deploying"
        ):
            raise ValueError("JWT_SECRET must be at least 32 characters in production.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
