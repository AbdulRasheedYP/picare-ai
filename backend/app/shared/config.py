"""Typed application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for PiCare AI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["development", "staging", "production"] = "development"
    app_name: str = "PiCare AI"
    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+asyncpg://picare:picare_dev_password@localhost:5432/picare_ai"

    session_secret_key: str = "replace-with-at-least-32-random-characters-for-local-dev"
    session_cookie_name: str = "picare_session"
    session_expire_minutes: int = 10080

    pi_api_base_url: str = "https://api.minepi.com"
    pi_api_key: str = ""
    enable_dev_mock_auth: bool = False

    gemini_api_key: str = ""
    gemini_analysis_model: str = "gemini-2.5-flash"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_embedding_dims: int = 768

    storage_backend: Literal["local", "s3"] = "local"
    local_upload_dir: str = "./uploads"
    max_upload_size_bytes: int = 5 * 1024 * 1024
    max_attachments_per_report: int = 3

    frontend_origin: str = "http://localhost:5173"
    public_portal_base_url: str = "http://localhost:5173"

    @model_validator(mode="after")
    def validate_security_invariants(self) -> "Settings":
        """Enforce non-negotiable environment security invariants."""
        if self.enable_dev_mock_auth and self.env != "development":
            raise ValueError(
                "ENABLE_DEV_MOCK_AUTH=true is strictly forbidden when ENV != 'development'."
            )
        if self.env != "development" and len(self.session_secret_key) < 32:
            raise ValueError(
                "SESSION_SECRET_KEY must be at least 32 characters outside development."
            )
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
