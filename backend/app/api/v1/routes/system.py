"""System-related API endpoints."""

from fastapi import APIRouter, Response, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.db.session import engine
from app.services.medical_document_scanner import MedicalDocumentScanner
from app.services.request_metrics import request_metrics

router = APIRouter()


@router.get("/metrics", include_in_schema=False)
def metrics() -> PlainTextResponse:
    """Expose low-cardinality aggregates for a private Prometheus scraper."""
    if not settings.metrics_enabled:
        return PlainTextResponse("metrics disabled\n", status_code=status.HTTP_404_NOT_FOUND)
    return PlainTextResponse(
        request_metrics.render(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


@router.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    """Return a minimal liveness response without requiring external services."""
    return {"status": "ok", "service": settings.app_name.lower().replace(" ", "-")}


@router.get("/ready", tags=["system"])
def readiness_check(response: Response) -> dict[str, object]:
    """Check the database connection and required production configuration."""
    database_connected = False
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        database_connected = True
    except SQLAlchemyError:
        database_connected = False

    database_configured = bool(settings.database_url)
    database_configuration_ready = (
        database_configured or settings.environment.lower() == "development"
    )
    document_storage_configured = settings.medical_document_storage_configured
    scanner_required = document_storage_configured and not (
        settings.environment.lower() == "staging"
        and not settings.medical_document_scan_enabled
    )
    scanner_connected = (
        MedicalDocumentScanner.is_available() if scanner_required else None
    )
    scanner_ready = not scanner_required or scanner_connected is True
    is_ready = database_connected and database_configuration_ready and scanner_ready
    payload: dict[str, object] = {
        "status": "ok" if is_ready else "not_ready",
        "service": settings.app_name.lower().replace(" ", "-"),
        "environment": settings.environment,
        "version": "0.1.0",
        "database_configured": database_configured,
        "database_connected": database_connected,
        "supabase_configured": bool(settings.supabase_url and settings.supabase_anon_key),
        "medical_document_storage_configured": document_storage_configured,
        "medical_document_scanner_required": scanner_required,
        "medical_document_scanner_connected": scanner_connected,
    }
    response.status_code = (
        status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE
    )
    return payload


@router.get("/info", tags=["system"])
def service_info() -> dict[str, str | bool]:
    """Return public metadata about the running API."""
    return {
        "name": settings.app_name,
        "version": "0.1.0",
        "environment": settings.environment,
        "api_version": settings.api_version,
        "docs_available": settings.environment.lower() == "development",
    }
