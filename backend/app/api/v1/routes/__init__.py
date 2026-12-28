"""Version 1 API routes."""

from .auth import router as auth_router
from .appointments import router as appointments_router
from .audit import router as audit_router
from .chat import router as chat_router
from .connections import router as connections_router
from .doctors import router as doctors_router
from .doctor_features import router as doctor_features_router
from .notifications import router as notifications_router
from .medical_records import router as medical_records_router
from .medical_documents import router as medical_documents_router
from .profile import router as profile_router
from .privacy_requests import router as privacy_requests_router
from .prescriptions import router as prescriptions_router
from .system import router as system_router
from .operations import router as operations_router
from .clinical_intelligence import router as clinical_intelligence_router
from .coordination_requests import router as coordination_requests_router
from .xray_screening import router as xray_screening_router
from .ct_screening import router as ct_screening_router
from .radiology import router as radiology_router

__all__ = [
    "auth_router",
    "appointments_router",
    "audit_router",
    "chat_router",
    "connections_router",
    "doctors_router",
    "doctor_features_router",
    "notifications_router",
    "medical_records_router",
    "medical_documents_router",
    "profile_router",
    "privacy_requests_router",
    "prescriptions_router",
    "system_router",
    "operations_router",
    "radiology_router",
    "clinical_intelligence_router",
    "coordination_requests_router",
    "xray_screening_router",
    "ct_screening_router",
]
