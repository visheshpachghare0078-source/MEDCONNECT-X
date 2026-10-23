"""Privacy-minimized administrator operations summary."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, text

from app.core.deps import require_roles
from app.db.session import SessionLocal, init_db
from app.models.appointment import Appointment
from app.models.appointment_reminder import AppointmentReminder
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
