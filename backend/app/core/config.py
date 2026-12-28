"""Environment-backed application settings."""

from ipaddress import ip_network
import secrets

from cryptography.fernet import Fernet
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "MEDCONNECT X API"
    environment: str = "development"
    sentry_dsn: str | None = None
    sentry_traces_sample_rate: float = Field(default=0.0, ge=0.0, le=0.2)
    metrics_enabled: bool = False
    doctor_discovery_ranking_enabled: bool = False
    api_version: str = "v1"
    database_url: str | None = None
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    supabase_url: str | None = None
    supabase_anon_key: str | None = None
    supabase_service_role_key: str | None = None
    medical_documents_bucket: str = "medical-record-documents"
    profile_photos_bucket: str = "profile-photos"
    profile_photo_max_bytes: int = Field(default=5 * 1024 * 1024, ge=1024, le=10 * 1024 * 1024)
    profile_photo_signed_url_ttl_seconds: int = Field(default=600, ge=60, le=3600)
    profile_photo_upload_user_rate_limit: int = Field(default=5, ge=1, le=100)
    profile_photo_upload_user_rate_window_seconds: int = Field(default=3600, ge=60, le=86400)
    medical_document_max_bytes: int = Field(default=20 * 1024 * 1024, ge=1024, le=20 * 1024 * 1024)
    medical_document_signed_url_ttl_seconds: int = Field(default=60, ge=30, le=300)
    medical_document_retention_days: int = Field(default=0, ge=0, le=36500)
    medical_document_scan_enabled: bool = True
    medical_document_scanner_host: str | None = None
    medical_document_scanner_port: int = Field(default=3310, ge=1, le=65535)
    medical_document_scanner_url: str | None = None
    medical_document_scanner_token: str | None = None
    medical_document_scanner_timeout_seconds: int = Field(default=30, ge=1, le=300)
    medical_document_upload_user_rate_limit: int = Field(default=10, ge=1, le=1000)
    medical_document_upload_user_rate_window_seconds: int = Field(default=3600, ge=1, le=86400)
    medical_document_link_user_rate_limit: int = Field(default=60, ge=1, le=1000)
    medical_document_link_user_rate_window_seconds: int = Field(default=3600, ge=1, le=86400)
    firebase_credentials_path: str | None = None
    firebase_project_id: str | None = None
    firebase_client_email: str | None = None
    firebase_private_key: str | None = None
    # AI / LLM configuration
    llm_api_key: str | None = None
    llm_base_url: str | None = None
    llm_model_name: str = "gemini-3.1-flash-lite"
    ai_features_enabled: bool = False
    care_navigator_enabled: bool = False
    care_navigator_intent_model_enabled: bool = False
    xray_screening_enabled: bool = False
    xray_screening_model_license_acknowledged: bool = False
    xray_screening_max_bytes: int = Field(default=10 * 1024 * 1024, ge=1024, le=20 * 1024 * 1024)
    xray_screening_retention_days: int = Field(default=0, ge=0, le=36500)
    xray_screening_upload_user_rate_limit: int = Field(default=5, ge=1, le=100)
    xray_screening_upload_user_rate_window_seconds: int = Field(default=3600, ge=60, le=86400)
    ct_screening_enabled: bool = False
    ct_screening_model_license_acknowledged: bool = False
    ct_screening_model_bundle_path: str | None = None
    ct_screening_max_bytes: int = Field(default=50 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024)
    ct_screening_retention_days: int = Field(default=0, ge=0, le=36500)
    ct_screening_upload_user_rate_limit: int = Field(default=5, ge=1, le=100)
    ct_screening_upload_user_rate_window_seconds: int = Field(default=3600, ge=60, le=86400)
    llm_timeout_seconds: int = Field(default=30, ge=1, le=120)
    llm_max_input_chars: int = Field(default=12000, ge=100, le=100000)
    llm_user_rate_limit: int = Field(default=10, ge=1, le=100)
    llm_user_rate_window_seconds: int = Field(default=3600, ge=1, le=86400)
    audio_transcription_enabled: bool = False
    audio_transcription_api_key: str | None = None
    audio_transcription_base_url: str | None = None
    audio_transcription_model: str = "whisper-1"
    audio_transcription_timeout_seconds: int = Field(default=60, ge=5, le=180)
    audio_transcription_user_rate_limit: int = Field(default=5, ge=1, le=50)
    audio_transcription_user_rate_window_seconds: int = Field(default=3600, ge=60, le=86400)

    # ZEGOCLOUD video calling
    zego_app_id: int | None = None
    zego_app_sign: str | None = None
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
    appointment_feedback_user_rate_limit: int = Field(default=10, ge=1, le=1000)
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
    mfa_encryption_key: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def ensure_jwt_secret(self) -> "Settings":
        """Use an ephemeral key for local development and require configured keys elsewhere."""
        if self.environment.lower() == "production" and self.xray_screening_enabled:
            raise ValueError("Experimental X-ray screening cannot be enabled in production.")
        if self.environment.lower() == "production" and self.ct_screening_enabled:
            raise ValueError("Experimental CT screening cannot be enabled in production.")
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
                    raise ValueError(
                        "TRUSTED_PROXY_IPS must contain IP addresses or CIDR networks."
                    ) from exc
        if self.smtp_starttls and self.smtp_use_ssl:
            raise ValueError("Configure either SMTP_STARTTLS or SMTP_USE_SSL, not both.")
        smtp_transport_is_encrypted = self.smtp_starttls or self.smtp_use_ssl
        if self.smtp_username and not smtp_transport_is_encrypted:
            raise ValueError("SMTP credentials require STARTTLS or SSL transport.")
        if (
            self.smtp_host
            and self.environment.lower() != "development"
            and not smtp_transport_is_encrypted
        ):
            raise ValueError("SMTP delivery outside development requires STARTTLS or SSL.")
        if self.environment.lower() != "development" and not self.mfa_encryption_key:
            raise ValueError("MFA_ENCRYPTION_KEY must be configured outside development.")
        if (
            self.environment.lower() != "development"
            and self.supabase_service_role_key
            and self.medical_document_retention_days <= 0
        ):
            raise ValueError(
                "MEDICAL_DOCUMENT_RETENTION_DAYS must be explicitly configured when document storage is enabled."
            )
        if (
            self.environment.lower() == "production"
            and self.supabase_service_role_key
            and (
                not self.medical_document_scan_enabled
                or not (
                    self.medical_document_scanner_host
                    or (self.medical_document_scanner_url and self.medical_document_scanner_token)
                )
            )
        ):
            raise ValueError(
                "Medical-document storage in production requires an enabled, configured malware scanner."
            )
        if self.medical_document_scanner_url:
            if not self.medical_document_scanner_token:
                raise ValueError("MEDICAL_DOCUMENT_SCANNER_TOKEN is required with the scanner URL.")
            if (
                self.environment.lower() != "development"
                and not self.medical_document_scanner_url.lower().startswith("https://")
            ):
                raise ValueError("MEDICAL_DOCUMENT_SCANNER_URL must use HTTPS outside development.")
        elif self.medical_document_scanner_token:
            raise ValueError("MEDICAL_DOCUMENT_SCANNER_URL is required with the scanner token.")
        if self.mfa_encryption_key:
            try:
                Fernet(self.mfa_encryption_key.encode("ascii"))
            except (UnicodeEncodeError, TypeError, ValueError) as exc:
                raise ValueError("MFA_ENCRYPTION_KEY must be a valid Fernet key.") from exc
        return self

    @property
    def password_recovery_email_configured(self) -> bool:
        """Return whether enough SMTP settings exist to deliver reset codes."""
        return bool(
            self.smtp_host
            and self.smtp_from_email
            and bool(self.smtp_username) == bool(self.smtp_password)
        )

    @property
    def medical_document_storage_configured(self) -> bool:
        """Return whether the server can access its private document bucket."""
        return bool(self.supabase_url and self.supabase_service_role_key)

    @property
    def medical_document_scanner_configured(self) -> bool:
        """Return whether the API can connect to the configured ClamAV daemon."""
        return bool(
            self.medical_document_scan_enabled
            and (
                (self.medical_document_scanner_url and self.medical_document_scanner_token)
                or (self.medical_document_scanner_host and self.medical_document_scanner_port)
            )
        )


settings = Settings()
