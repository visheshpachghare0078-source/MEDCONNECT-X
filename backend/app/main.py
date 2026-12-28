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
    doctor_features_router,
    operations_router,
    medical_records_router,
    medical_documents_router,
    notifications_router,
    profile_router,
    privacy_requests_router,
    prescriptions_router,
    system_router,
    clinical_intelligence_router,
    coordination_requests_router,
    xray_screening_router,
    ct_screening_router,
    radiology_router,
)
from app.core.config import settings
from app.core.observability import initialize_error_reporting
from app.db.session import init_db
from app.middleware.request_logging import PrivacyRequestLoggingMiddleware
from app.services.firebase_service import initialize_firebase_admin


def create_app() -> PrivacyRequestLoggingMiddleware:
    """Build the FastAPI application with modular routers."""
    initialize_error_reporting()
    init_db()
    initialize_firebase_admin()
    is_development = settings.environment.lower() == "development"
    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Modular monolith API for secure doctor-patient communication.",
        docs_url="/docs" if is_development else None,
        redoc_url="/redoc" if is_development else None,
        openapi_url="/openapi.json" if is_development else None,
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
        expose_headers=["X-Request-ID"],
    )
    application.include_router(system_router, prefix="/api/v1")
    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(profile_router, prefix="/api/v1")
    application.include_router(privacy_requests_router, prefix="/api/v1")
    application.include_router(prescriptions_router, prefix="/api/v1")
    application.include_router(doctors_router, prefix="/api/v1")
    application.include_router(doctor_features_router, prefix="/api/v1")
    application.include_router(notifications_router, prefix="/api/v1")
    application.include_router(appointments_router, prefix="/api/v1")
    application.include_router(audit_router, prefix="/api/v1")
    application.include_router(chat_router, prefix="/api/v1")
    application.include_router(medical_records_router, prefix="/api/v1")
    application.include_router(medical_documents_router, prefix="/api/v1")
    application.include_router(connections_router, prefix="/api/v1")
    application.include_router(operations_router, prefix="/api/v1")
    application.include_router(clinical_intelligence_router, prefix="/api/v1")
    application.include_router(coordination_requests_router, prefix="/api/v1")
    application.include_router(xray_screening_router, prefix="/api/v1")
    application.include_router(ct_screening_router, prefix="/api/v1")
    application.include_router(radiology_router, prefix="/api/v1")
    # Keep the request logger outside FastAPI's exception middleware so even
    # unexpected 500 responses receive the correlation header.
    return PrivacyRequestLoggingMiddleware(application)


app = create_app()
