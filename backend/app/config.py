from __future__ import annotations

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "sqlite:///./devflow.db"
    jwt_secret: str = "development-only-change-before-deploying"
    access_token_expire_minutes: int = 60
    frontend_origin: str = "http://localhost:3000"
    gemini_api_key: Optional[str] = None
    upload_dir: str = "./uploads"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
