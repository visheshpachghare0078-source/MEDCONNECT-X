"""Environment-backed application settings."""

import secrets

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "MEDCONNECT X API"
    environment: str = "development"
    api_version: str = "v1"
    database_url: str | None = None
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    supabase_url: str | None = None
    supabase_anon_key: str | None = None
    supabase_service_role_key: str | None = None
    firebase_credentials_path: str | None = None
    daily_api_key: str | None = None
    jwt_secret: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def ensure_jwt_secret(self) -> "Settings":
        """Use an ephemeral key for local development and require configured keys elsewhere."""
        if not self.jwt_secret:
            if self.environment.lower() == "development":
                self.jwt_secret = secrets.token_urlsafe(48)
            else:
                raise ValueError("JWT_SECRET must be configured outside development.")
        return self


settings = Settings()
