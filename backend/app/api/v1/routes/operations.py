"""Privacy-minimized administrator operations summary."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, text

from app.core.config import settings
from app.core.deps import require_roles
from app.db.session import SessionLocal, init_db
from app.models.appointment import Appointment
from app.models.appointment_reminder import AppointmentReminder
from app.models.clinical_intelligence import ClinicalAlert, ClinicalSummary, PatientVital
from app.models.doctor_verification import DoctorVerification
from app.models.notification_delivery import NotificationDelivery
from app.models.user import User

router = APIRouter()


@router.get("/admin/operations-summary", tags=["admin operations"])
def operations_summary(_: User = Depends(require_roles("admin"))) -> dict[str, object]:
    """Return aggregate queue and delivery counts without user or clinical data."""
    init_db()
    now = datetime.now(timezone.utc)
    with SessionLocal() as session:
        try:
            session.execute(text("SELECT 1"))
            database_status = "connected"
        except Exception:
            return {
                "database": "unavailable",
                "pending_doctor_verifications": None,
                "appointments": None,
                "due_reminders": None,
                "failed_notifications_24h": None,
                "generated_at": now,
            }
        pending_verification = session.query(func.count(DoctorVerification.id)).filter(
            DoctorVerification.status == "pending"
        ).scalar() or 0
        appointments = {
            status: session.query(func.count(Appointment.id)).filter(Appointment.status == status).scalar() or 0
            for status in ("pending", "confirmed", "cancelled", "declined")
        }
        due_reminders = session.query(func.count(AppointmentReminder.id)).join(
            Appointment, Appointment.id == AppointmentReminder.appointment_id,
        ).filter(
            AppointmentReminder.sent_at.is_(None),
            AppointmentReminder.scheduled_for <= now,
            Appointment.status == "confirmed",
            Appointment.proposed_starts_at.is_(None),
        ).scalar() or 0
        failed_notifications = session.query(func.count(NotificationDelivery.id)).filter(
            NotificationDelivery.status == "failed",
            NotificationDelivery.created_at >= now - timedelta(hours=24),
        ).scalar() or 0
    return {
        "database": database_status,
        "pending_doctor_verifications": pending_verification,
        "appointments": appointments,
        "due_reminders": due_reminders,
        "failed_notifications_24h": failed_notifications,
        "generated_at": now,
    }


@router.get("/admin/ai-analytics-summary", tags=["admin operations"])
def ai_analytics_summary(_: User = Depends(require_roles("admin"))) -> dict[str, object]:
    """Return aggregate AI, vitals, clinical summary, and safety alert telemetry."""
    init_db()
    now = datetime.now(timezone.utc)
    with SessionLocal() as session:
        active_users_count = session.query(func.count(User.id)).scalar() or 0
        total_vitals_logged = session.query(func.count(PatientVital.id)).scalar() or 0
        abnormal_vitals_count = (
            session.query(func.count(PatientVital.id))
            .filter(PatientVital.is_abnormal.is_(True))
            .scalar()
            or 0
        )
        total_clinical_summaries = session.query(func.count(ClinicalSummary.id)).scalar() or 0
        approved_summaries = (
            session.query(func.count(ClinicalSummary.id))
            .filter(ClinicalSummary.is_doctor_approved.is_(True))
            .scalar()
            or 0
        )
        unresolved_alerts_count = (
            session.query(func.count(ClinicalAlert.id))
            .filter(ClinicalAlert.acknowledged_at.is_(None))
            .scalar()
            or 0
        )
    return {
        "active_users_count": active_users_count,
        "total_vitals_logged": total_vitals_logged,
        "abnormal_vitals_count": abnormal_vitals_count,
        "total_clinical_summaries": total_clinical_summaries,
        "approved_summaries": approved_summaries,
        "unresolved_alerts_count": unresolved_alerts_count,
        "ai_features_enabled": settings.ai_features_enabled,
        "dl_inference_enabled": settings.dl_inference_enabled,
        "doctor_discovery_ranking_enabled": settings.doctor_discovery_ranking_enabled,
        "generated_at": now,
    }
