"""System-related API endpoints."""

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter()


@router.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    """Return a minimal liveness response without requiring external services."""
    return {"status": "ok", "service": settings.app_name.lower().replace(" ", "-")}


@router.get("/ready", tags=["system"])
def readiness_check() -> dict[str, object]:
    """Report whether the service and required external configuration are ready."""
    return {
        "status": "ok",
        "service": settings.app_name.lower().replace(" ", "-"),
        "environment": settings.environment,
        "version": "0.1.0",
        "database_configured": bool(settings.database_url),
        "supabase_configured": bool(settings.supabase_url and settings.supabase_anon_key),
    }


@router.get("/info", tags=["system"])
def service_info() -> dict[str, str | bool]:
    """Return public metadata about the running API."""
    return {
        "name": settings.app_name,
        "version": "0.1.0",
        "environment": settings.environment,
        "api_version": settings.api_version,
        "docs_available": True,
    }
