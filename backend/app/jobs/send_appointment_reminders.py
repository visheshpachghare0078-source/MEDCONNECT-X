"""Send due appointment push reminders; run this command once per minute."""

from datetime import datetime, timezone

from sqlalchemy import select
import firebase_admin

from app.db.session import SessionLocal, init_db
from app.models.appointment import Appointment
from app.models.appointment_reminder import AppointmentReminder
from app.models.prescription_reminder import PrescriptionReminder
from app.services.firebase_service import initialize_firebase_admin
from app.services.notification_service import NotificationService


def send_due_reminders(*, limit: int = 250) -> int:
    init_db()
    initialize_firebase_admin()
    try:
        firebase_admin.get_app()
    except ValueError as exc:
        raise RuntimeError("Firebase Admin credentials must be configured before running the reminder job.") from exc
    now = datetime.now(timezone.utc)
    deliveries: list[tuple[str, str]] = []
    with SessionLocal() as session:
        due = session.scalars(
            select(AppointmentReminder)
            .join(Appointment, Appointment.id == AppointmentReminder.appointment_id)
            .where(
                AppointmentReminder.sent_at.is_(None),
                AppointmentReminder.scheduled_for <= now,
                # A rescheduled appointment keeps its old reminder rows for
                # auditability. Only send reminders for the active schedule.
                AppointmentReminder.schedule_version == Appointment.schedule_version,
                Appointment.status == "confirmed",
                Appointment.proposed_starts_at.is_(None),
            )
            .order_by(AppointmentReminder.scheduled_for, AppointmentReminder.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        ).all()
        for reminder in due:
            lead = "about 24 hours" if reminder.minutes_before == 1440 else "about 1 hour"
            deliveries.append((reminder.user_id, lead))
            reminder.sent_at = now
        session.commit()

    for user_id, lead in deliveries:
        NotificationService.send_to_user(
            user_id,
            title="Appointment reminder",
            body=f"You have a confirmed appointment in {lead}.",
            event="appointment_reminder",
        )

    med_deliveries: list[tuple[str, str, str]] = []
    with SessionLocal() as session:
        due_meds = session.scalars(
            select(PrescriptionReminder)
            .where(
                PrescriptionReminder.sent_at.is_(None),
                PrescriptionReminder.scheduled_for <= now,
            )
            .order_by(PrescriptionReminder.scheduled_for, PrescriptionReminder.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        ).all()
        for med in due_meds:
            med_deliveries.append((med.patient_id, med.medication_name, med.dosage))
            med.sent_at = now
        session.commit()

    for patient_id, medication_name, dosage in med_deliveries:
        NotificationService.send_to_user(
            patient_id,
            title="Medication reminder",
            body=f"Time to take {medication_name} ({dosage}).",
            event="medication_reminder",
        )
    return len(deliveries) + len(med_deliveries)


if __name__ == "__main__":
    print(f"Sent {send_due_reminders()} appointment reminder notifications.")
