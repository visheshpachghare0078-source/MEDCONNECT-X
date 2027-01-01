"""Database engine and session helpers."""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.db.base import Base


DATABASE_URL = settings.database_url or "sqlite:///:memory:"
database_url = make_url(DATABASE_URL)
if database_url.drivername in ("postgresql", "postgres"):
    database_url = database_url.set(drivername="postgresql+psycopg")

is_sqlite = database_url.get_backend_name() == "sqlite"
connect_args = {"check_same_thread": False} if is_sqlite else {}
engine_kwargs = {"connect_args": connect_args, "pool_pre_ping": True}
if is_sqlite:
    engine_kwargs["poolclass"] = StaticPool
else:
    # Keep per-process pools small so Render + local Docker + migrations fit
    # comfortably inside Supabase's Free-tier pooler limit (15 in session mode).
    engine_kwargs.update(
        pool_size=2,
        max_overflow=2,
        pool_timeout=30,
        pool_recycle=300,
    )
    if database_url.port == 6543:
        # Supabase Transaction pooler requires server-side prepared statements off.
        connect_args["prepare_threshold"] = None

engine = create_engine(database_url, **engine_kwargs)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
_development_schema_initialized = False


def init_db() -> None:
    """Create ORM tables only for local development; deploy via Alembic elsewhere."""
    global _development_schema_initialized
    if settings.environment.lower() != "development" or _development_schema_initialized:
        return

    # Import every model before create_all so tables are registered even when
    # callers initialize the database outside the API import path.
    from app.models import (  # noqa: F401
        appointment,
            appointment_feedback,
            appointment_reminder,
        audit_event,
        care_connection,
        coordination_request,
        chat_message,
        device_token,
        doctor_verification,
            doctor_availability,
        medical_record,
        medical_record_document,
            xray_study,
            ct_study,
        password_reset_token,
        prescription,
        privacy_request,
        user_preference,
        notification_delivery,
        profile,
        rate_limit_bucket,
        revoked_access_token,
        user,
    )

    Base.metadata.create_all(bind=engine)
    _development_schema_initialized = True


def get_db() -> Session:
    """Yield a database session for request-scoped use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
