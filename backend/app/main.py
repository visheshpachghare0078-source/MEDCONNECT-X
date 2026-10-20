"""FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.routes import (
    auth_router,
    appointments_router,
    audit_router,
    chat_router,
    connections_router,
    doctors_router,
    medical_records_router,
    notifications_router,
    profile_router,
    prescriptions_router,
    system_router,
)
from app.core.config import settings
from app.db.session import init_db
from app.services.firebase_service import initialize_firebase_admin


def create_app() -> FastAPI:
    """Build the FastAPI application with modular routers."""
    init_db()
    initialize_firebase_admin()
    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Modular monolith API for secure doctor-patient communication.",
    )
    allowed_origins = [
        origin.strip()
        for origin in settings.cors_origins.split(",")
        if origin.strip()
    ]
    application.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )
    application.include_router(system_router, prefix="/api/v1")
    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(profile_router, prefix="/api/v1")
    application.include_router(prescriptions_router, prefix="/api/v1")
    application.include_router(doctors_router, prefix="/api/v1")
    application.include_router(notifications_router, prefix="/api/v1")
    application.include_router(appointments_router, prefix="/api/v1")
    application.include_router(audit_router, prefix="/api/v1")
    application.include_router(chat_router, prefix="/api/v1")
    application.include_router(medical_records_router, prefix="/api/v1")
    application.include_router(connections_router, prefix="/api/v1")
    return application


app = create_app()
