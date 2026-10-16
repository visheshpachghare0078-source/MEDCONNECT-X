"""FastAPI application entry point."""

from fastapi import FastAPI

from app.api.v1.routes import (
    auth_router,
    connections_router,
    doctors_router,
    profile_router,
    system_router,
)
from app.core.config import settings
from app.db.session import init_db


def create_app() -> FastAPI:
    """Build the FastAPI application with modular routers."""
    init_db()
    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Modular monolith API for secure doctor-patient communication.",
    )
    application.include_router(system_router, prefix="/api/v1")
    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(profile_router, prefix="/api/v1")
    application.include_router(doctors_router, prefix="/api/v1")
    application.include_router(connections_router, prefix="/api/v1")
    return application


app = create_app()
