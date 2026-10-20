"""Environment-backed application settings."""

from ipaddress import ip_network
import secrets

from pydantic import Field, model_validator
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
    trusted_proxy_ips: str = ""
    auth_login_rate_limit: int = Field(default=20, ge=1, le=1000)
    auth_login_rate_window_seconds: int = Field(default=900, ge=1, le=86400)
    auth_register_rate_limit: int = Field(default=10, ge=1, le=1000)
    auth_register_rate_window_seconds: int = Field(default=3600, ge=1, le=86400)
    video_session_user_rate_limit: int = Field(default=10, ge=1, le=1000)
    video_session_user_rate_window_seconds: int = Field(default=3600, ge=1, le=86400)
    doctor_directory_user_rate_limit: int = Field(default=90, ge=1, le=1000)
    doctor_directory_user_rate_window_seconds: int = Field(default=60, ge=1, le=86400)
    chat_send_user_rate_limit: int = Field(default=30, ge=1, le=1000)
    chat_send_user_rate_window_seconds: int = Field(default=60, ge=1, le=86400)
    device_token_user_rate_limit: int = Field(default=10, ge=1, le=1000)
    device_token_user_rate_window_seconds: int = Field(default=3600, ge=1, le=86400)
    admin_audit_user_rate_limit: int = Field(default=60, ge=1, le=1000)
    admin_audit_user_rate_window_seconds: int = Field(default=300, ge=1, le=86400)
    password_reset_request_rate_limit: int = Field(default=5, ge=1, le=1000)
    password_reset_request_rate_window_seconds: int = Field(default=3600, ge=1, le=86400)
    password_reset_confirm_rate_limit: int = Field(default=10, ge=1, le=1000)
    password_reset_confirm_rate_window_seconds: int = Field(default=900, ge=1, le=86400)
    password_reset_token_ttl_minutes: int = Field(default=30, ge=5, le=120)
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_starttls: bool = True
    smtp_use_ssl: bool = False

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
        for entry in self.trusted_proxy_ips.split(","):
            candidate = entry.strip()
            if candidate:
                try:
                    ip_network(candidate, strict=False)
                except ValueError as exc:
                    raise ValueError("TRUSTED_PROXY_IPS must contain IP addresses or CIDR networks.") from exc
        if self.smtp_starttls and self.smtp_use_ssl:
            raise ValueError("Configure either SMTP_STARTTLS or SMTP_USE_SSL, not both.")
        return self

    @property
    def password_recovery_email_configured(self) -> bool:
        """Return whether enough SMTP settings exist to deliver reset codes."""
        return bool(
            self.smtp_host
            and self.smtp_from_email
            and bool(self.smtp_username) == bool(self.smtp_password)
        )


settings = Settings()
