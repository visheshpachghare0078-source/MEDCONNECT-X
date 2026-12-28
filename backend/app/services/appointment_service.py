"""Use cases for patient-proposed appointment scheduling."""

from __future__ import annotations

from datetime import datetime, timezone
from datetime import timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal, init_db
from app.models.appointment import Appointment
from app.models.appointment_reminder import AppointmentReminder
from app.models.clinical_intelligence import ClinicalAlert, PatientVital
from app.models.doctor_availability import DoctorAvailability
from app.models.care_connection import CareConnection
from app.models.user import User
from app.repositories.appointment_repository import AppointmentRepository
from app.repositories.doctor_verification_repository import DoctorVerificationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.appointments import (
    AppointmentCreate,
    AppointmentResponse,
    AppointmentRescheduleCreate,
)
from app.services.audit_service import AuditService
from app.services.errors import ConflictError, ResourceNotFoundError
from app.services.notification_service import NotificationService


class AppointmentService:
    _URGENT_REASON_KEYWORDS: tuple[str, ...] = (
        "chest pain",
        "shortness of breath",
        "difficulty breathing",
        "unconscious",
        "severe bleeding",
        "stroke",
        "heart attack",
        "seizure",
        "fainting",
        "emergency",
    )
    _HIGH_REASON_KEYWORDS: tuple[str, ...] = (
        "high fever",
        "severe pain",
        "palpitations",
        "dizziness",
        "vomiting",
        "breathing",
        "bleeding",
        "swelling",
        "infection",
        "injury",
        "fever",
        "pain",
        "urgent",
    )

    @classmethod
    def create(cls, patient: User, payload: AppointmentCreate) -> AppointmentResponse:
        cls.initialize()
        with SessionLocal() as session:
            connection = session.get(CareConnection, payload.connection_id)
            if connection is None or connection.patient_id != patient.id:
                raise ResourceNotFoundError("Care connection not found.")
            if connection.status != "accepted":
                raise ConflictError("Appointments require an active care connection.")

            repository = AppointmentRepository(session)
            cls._lock_doctor_schedule(session, connection.doctor_id)
            if repository.doctor_has_conflict(
                connection.doctor_id,
                payload.starts_at,
                payload.ends_at,
                exclude_id="",
            ):
                raise ConflictError("Doctor is busy and not available at this time.")

            is_urgent_request = bool(
                payload.reason and "[urgent]" in payload.reason.lower()
            )
            availability = session.query(DoctorAvailability).filter_by(doctor_id=connection.doctor_id).all()
            if availability and not is_urgent_request:
                fits_published_hours = False
                for block in availability:
                    local_start = payload.starts_at.astimezone(ZoneInfo(block.timezone))
                    local_end = payload.ends_at.astimezone(ZoneInfo(block.timezone))
                    if (
                        local_start.weekday() == block.weekday
                        and local_end.date() == local_start.date()
                        and local_start.strftime("%H:%M") >= block.starts_at
                        and local_end.strftime("%H:%M") <= block.ends_at
                    ):
                        fits_published_hours = True
                        break
                if not fits_published_hours:
                    raise ConflictError("Requested time is outside the doctor's published availability.")

            cleaned_reason = payload.reason.strip() if payload.reason else None
            if not cleaned_reason:
                cleaned_reason = None
            appointment = Appointment(
                id=str(uuid4()),
                connection_id=connection.id,
                patient_id=connection.patient_id,
                doctor_id=connection.doctor_id,
                starts_at=payload.starts_at,
                ends_at=payload.ends_at,
                reason=cleaned_reason,
            )
            AuditService.record(
                session,
                actor_user_id=patient.id,
                action="appointment.created",
                resource_type="appointment",
                resource_id=appointment.id,
            )
            AppointmentRepository(session).create(appointment)
            response = cls._response(session, appointment)

        NotificationService.send_to_user(
            response.doctor_id,
            title="New appointment request",
            body="A patient has requested an appointment.",
            event="appointment_created",
        )
        return response

    @classmethod
    def list_for_user(
        cls,
        user: User,
        *,
        limit: int = 50,
        after_starts_at: datetime | None = None,
        after_created_at: datetime | None = None,
        after_appointment_id: str | None = None,
    ) -> list[AppointmentResponse]:
        cls.initialize()
        with SessionLocal() as session:
            items = AppointmentRepository(session).list_for_user(
                user.id,
                limit=limit,
                after_starts_at=after_starts_at,
                after_created_at=after_created_at,
                after_appointment_id=after_appointment_id,
            )
            response = [cls._response(session, item) for item in items]
            if user.role == "doctor" and response:
                priority_map = cls._patient_priorities(
                    session, {item.patient_id for item in response}
                )
                for item in response:
                    level, score, reason = priority_map.get(
                        item.patient_id, ("normal", 0, None)
                    )
                    reason_score, reason_label = cls._reason_priority(item.reason)
                    total_score = min(score + reason_score, 100)
                    parts = [p for p in (reason_label, reason) if p]
                    if total_score >= 60:
                        level = "urgent"
                    elif total_score >= 25:
                        level = "high"
                    else:
                        level = "normal"
                    item.priority_level = level
                    item.priority_score = total_score
                    item.priority_reason = " · ".join(parts) if parts else None
                response.sort(
                    key=lambda item: (
                        0 if item.status in ("pending", "confirmed") else 1,
                        -item.priority_score,
                        item.starts_at,
                        item.created_at,
                        item.id,
                    )
                )
            AuditService.record(
                session,
                actor_user_id=user.id,
                action="appointment.collection_read",
                resource_type="appointment_collection",
                resource_id=user.id,
            )
            session.commit()
            return response

    @classmethod
    def respond(
        cls,
        doctor: User,
        appointment_id: str,
        decision: str,
    ) -> AppointmentResponse:
        cls.initialize()
        with SessionLocal() as session:
            repository = AppointmentRepository(session)
            snapshot = repository.get_by_id(appointment_id)
            if snapshot is None or snapshot.doctor_id != doctor.id:
                raise ResourceNotFoundError("Appointment not found.")
            cls._lock_doctor_schedule(session, doctor.id)
            appointment = repository.get_by_id(appointment_id, for_update=True)
            if appointment is None or appointment.doctor_id != doctor.id:
                raise ResourceNotFoundError("Appointment not found.")
            if appointment.status != "pending":
                raise ConflictError("Only pending appointments can be answered.")
            connection = session.get(CareConnection, appointment.connection_id)
            if connection is None or connection.status != "accepted":
                raise ConflictError("The care connection is no longer active.")
            if decision == "confirmed" and repository.doctor_has_conflict(
                doctor.id,
                appointment.starts_at,
                appointment.ends_at,
                exclude_id=appointment.id,
            ):
                raise ConflictError(
                    "Doctor is busy and not available at this time. This time overlaps another confirmed appointment."
                )

            appointment.status = decision
            appointment.responded_at = datetime.now(timezone.utc)
            if decision == "confirmed":
                now = datetime.now(timezone.utc)
                appointment_start = appointment.starts_at
                if appointment_start.tzinfo is None:
                    appointment_start = appointment_start.replace(tzinfo=timezone.utc)
                for participant_id in (appointment.patient_id, appointment.doctor_id):
                    cls._add_reminders(session, appointment, participant_id, appointment_start, now)
            AuditService.record(
                session,
                actor_user_id=doctor.id,
                action=f"appointment.{decision}",
                resource_type="appointment",
                resource_id=appointment.id,
            )
            session.commit()
            session.refresh(appointment)
            response = cls._response(session, appointment)

        NotificationService.send_to_user(
            response.patient_id,
            title="Appointment update",
            body="Your doctor confirmed the appointment." if decision == "confirmed" else "Your doctor declined the appointment.",
            event="appointment_updated",
        )
        return response

    @classmethod
    def request_reschedule(
        cls, user: User, appointment_id: str, payload: AppointmentRescheduleCreate
    ) -> AppointmentResponse:
        cls.initialize()
        with SessionLocal() as session:
            repository = AppointmentRepository(session)
            snapshot = repository.get_by_id(appointment_id)
            if snapshot is None or user.id not in {snapshot.patient_id, snapshot.doctor_id}:
                raise ResourceNotFoundError("Appointment not found.")
            cls._lock_doctor_schedule(session, snapshot.doctor_id)
            appointment = repository.get_by_id(appointment_id, for_update=True)
            if appointment is None or user.id not in {appointment.patient_id, appointment.doctor_id}:
                raise ResourceNotFoundError("Appointment not found.")
            if appointment.status != "confirmed":
                raise ConflictError("Only confirmed appointments can be rescheduled.")
            if appointment.proposed_starts_at is not None:
                raise ConflictError("A reschedule request is already awaiting a response.")
            connection = session.get(CareConnection, appointment.connection_id)
            if connection is None or connection.status != "accepted":
                raise ConflictError("The care connection is no longer active.")
            cls._require_available(session, appointment.doctor_id, payload.starts_at, payload.ends_at)
            if repository.doctor_has_conflict(
                appointment.doctor_id,
                payload.starts_at,
                payload.ends_at,
                exclude_id=appointment.id,
            ):
                raise ConflictError(
                    "Doctor is busy and not available at this time. The proposed time overlaps another confirmed appointment."
                )
            appointment.proposed_starts_at = payload.starts_at
            appointment.proposed_ends_at = payload.ends_at
            appointment.reschedule_requested_by_user_id = user.id
            AuditService.record(
                session,
                actor_user_id=user.id,
                action="appointment.reschedule_requested",
                resource_type="appointment",
                resource_id=appointment.id,
            )
            session.commit()
            session.refresh(appointment)
            response = cls._response(session, appointment)
            recipient_id = appointment.doctor_id if user.id == appointment.patient_id else appointment.patient_id
        NotificationService.send_to_user(
            recipient_id,
            title="Appointment change requested",
            body="Your care team has proposed a new appointment time.",
            event="appointment_reschedule",
        )
        return response

    @classmethod
    def respond_to_reschedule(
        cls, user: User, appointment_id: str, decision: str
    ) -> AppointmentResponse:
        cls.initialize()
        with SessionLocal() as session:
            repository = AppointmentRepository(session)
            snapshot = repository.get_by_id(appointment_id)
            if snapshot is None or user.id not in {snapshot.patient_id, snapshot.doctor_id}:
                raise ResourceNotFoundError("Appointment not found.")
            cls._lock_doctor_schedule(session, snapshot.doctor_id)
            appointment = repository.get_by_id(appointment_id, for_update=True)
            if appointment is None or user.id not in {appointment.patient_id, appointment.doctor_id}:
                raise ResourceNotFoundError("Appointment not found.")
            if appointment.status != "confirmed" or appointment.proposed_starts_at is None or appointment.proposed_ends_at is None:
                raise ConflictError("There is no pending reschedule request.")
            if appointment.reschedule_requested_by_user_id == user.id:
                raise ConflictError("The other appointment participant must respond to this request.")
            if cls._utc(appointment.proposed_starts_at) <= datetime.now(timezone.utc):
                appointment.proposed_starts_at = None
                appointment.proposed_ends_at = None
                appointment.reschedule_requested_by_user_id = None
                session.commit()
                raise ConflictError("The proposed appointment time has passed.")
            if decision == "accepted":
                cls._require_available(
                    session,
                    appointment.doctor_id,
                    appointment.proposed_starts_at,
                    appointment.proposed_ends_at,
                )
                if repository.doctor_has_conflict(
                    appointment.doctor_id,
                    appointment.proposed_starts_at,
                    appointment.proposed_ends_at,
                    exclude_id=appointment.id,
                ):
                    raise ConflictError("The proposed time now overlaps another confirmed appointment.")
                appointment.starts_at = appointment.proposed_starts_at
                appointment.ends_at = appointment.proposed_ends_at
                appointment.schedule_version += 1
                now = datetime.now(timezone.utc)
                session.query(AppointmentReminder).filter(
                    AppointmentReminder.appointment_id == appointment.id,
                    AppointmentReminder.sent_at.is_(None),
                ).update({AppointmentReminder.sent_at: now}, synchronize_session=False)
                for participant_id in (appointment.patient_id, appointment.doctor_id):
                    cls._add_reminders(
                        session, appointment, participant_id, appointment.starts_at, now
                    )
            appointment.proposed_starts_at = None
            appointment.proposed_ends_at = None
            appointment.reschedule_requested_by_user_id = None
            AuditService.record(
                session,
                actor_user_id=user.id,
                action=f"appointment.reschedule_{decision}",
                resource_type="appointment",
                resource_id=appointment.id,
            )
            session.commit()
            session.refresh(appointment)
            response = cls._response(session, appointment)
            other_user_id = appointment.doctor_id if user.id == appointment.patient_id else appointment.patient_id
        NotificationService.send_to_user(
            other_user_id,
            title="Appointment change update",
            body="A proposed appointment time was accepted." if decision == "accepted" else "A proposed appointment time was declined.",
            event="appointment_updated",
        )
        return response

    @classmethod
    def cancel(cls, user: User, appointment_id: str) -> AppointmentResponse:
        cls.initialize()
        with SessionLocal() as session:
            repository = AppointmentRepository(session)
            appointment = repository.get_by_id(appointment_id, for_update=True)
            if appointment is None or user.id not in {appointment.patient_id, appointment.doctor_id}:
                raise ResourceNotFoundError("Appointment not found.")
            if appointment.status not in {"pending", "confirmed"}:
                raise ConflictError("Only pending or confirmed appointments can be cancelled.")
            appointment.status = "cancelled"
            appointment.cancelled_at = datetime.now(timezone.utc)
            appointment.proposed_starts_at = None
            appointment.proposed_ends_at = None
            appointment.reschedule_requested_by_user_id = None
            AuditService.record(
                session,
                actor_user_id=user.id,
                action="appointment.cancelled",
                resource_type="appointment",
                resource_id=appointment.id,
            )
            session.commit()
            session.refresh(appointment)
            response = cls._response(session, appointment)
            other_user_id = appointment.doctor_id if user.id == appointment.patient_id else appointment.patient_id
        NotificationService.send_to_user(
            other_user_id,
            title="Appointment cancelled",
            body="An appointment with your care team was cancelled.",
            event="appointment_cancelled",
        )
        return response

    @classmethod
    def initialize(cls) -> None:
        init_db()

    @staticmethod
    def _lock_doctor_schedule(session: Session, doctor_id: str) -> None:
        """Serialize appointment confirmations and reschedules for one doctor."""
        session.execute(
            select(User.id).where(User.id == doctor_id).with_for_update()
        ).scalar_one_or_none()

    @staticmethod
    def _response(session: Session, appointment: Appointment) -> AppointmentResponse:
        users = UserRepository(session)
        patient = users.get_by_id(appointment.patient_id)
        doctor = users.get_by_id(appointment.doctor_id)
        if patient is None or doctor is None:
            raise ResourceNotFoundError("Appointment participant not found.")
        verification = DoctorVerificationRepository(session).get_latest_for_doctor(doctor.id)
        return AppointmentResponse(
            id=appointment.id,
            connection_id=appointment.connection_id,
            patient_id=patient.id,
            patient_name=patient.full_name or "Patient",
            doctor_id=doctor.id,
            doctor_name=doctor.full_name or "Doctor",
            specialty=verification.specialty if verification else "",
            starts_at=AppointmentService._utc(appointment.starts_at),
            ends_at=AppointmentService._utc(appointment.ends_at),
            reason=appointment.reason,
            status=appointment.status,
            created_at=AppointmentService._utc(appointment.created_at),
            responded_at=AppointmentService._utc_optional(appointment.responded_at),
            cancelled_at=AppointmentService._utc_optional(appointment.cancelled_at),
            proposed_starts_at=AppointmentService._utc_optional(appointment.proposed_starts_at),
            proposed_ends_at=AppointmentService._utc_optional(appointment.proposed_ends_at),
            reschedule_requested_by_user_id=appointment.reschedule_requested_by_user_id,
            schedule_version=appointment.schedule_version,
        )

    @staticmethod
    def _add_reminders(
        session: Session,
        appointment: Appointment,
        user_id: str,
        starts_at: datetime,
        now: datetime,
    ) -> None:
        starts_at = AppointmentService._utc(starts_at)
        now = AppointmentService._utc(now)
        for lead_minutes in (1440, 60):
            scheduled_for = starts_at - timedelta(minutes=lead_minutes)
            if scheduled_for > now:
                session.add(AppointmentReminder(
                    id=str(uuid4()), appointment_id=appointment.id, user_id=user_id,
                    minutes_before=lead_minutes, schedule_version=appointment.schedule_version,
                    scheduled_for=scheduled_for,
                ))

    @staticmethod
    def _require_available(
        session: Session, doctor_id: str, starts_at: datetime, ends_at: datetime
    ) -> None:
        starts_at = AppointmentService._utc(starts_at)
        ends_at = AppointmentService._utc(ends_at)
        availability = session.query(DoctorAvailability).filter_by(doctor_id=doctor_id).all()
        if not availability:
            return
        fits = any(
            (local_start := starts_at.astimezone(ZoneInfo(block.timezone))).weekday() == block.weekday
            and (local_end := ends_at.astimezone(ZoneInfo(block.timezone))).date() == local_start.date()
            and local_start.strftime("%H:%M") >= block.starts_at
            and local_end.strftime("%H:%M") <= block.ends_at
            for block in availability
        )
        if not fits:
            raise ConflictError("Requested time is outside the doctor's published availability.")

    @classmethod
    def _reason_priority(cls, reason: str | None) -> tuple[int, str | None]:
        if not reason:
            return 0, None
        lowered = reason.lower()
        for keyword in cls._URGENT_REASON_KEYWORDS:
            if keyword in lowered:
                return 60, f"Reason urgency: {keyword}"
        for keyword in cls._HIGH_REASON_KEYWORDS:
            if keyword in lowered:
                return 25, f"Reason note: {keyword}"
        return 0, None

    @staticmethod
    def _patient_priorities(
        session: Session, patient_ids: set[str]
    ) -> dict[str, tuple[str, int, str | None]]:
        if not patient_ids:
            return {}
        alert_rows = session.execute(
            select(
                ClinicalAlert.patient_id,
                ClinicalAlert.severity,
                ClinicalAlert.title,
                ClinicalAlert.alert_type,
            )
            .where(
                ClinicalAlert.patient_id.in_(patient_ids),
                ClinicalAlert.acknowledged_at.is_(None),
                ClinicalAlert.severity.in_(("urgent", "warning")),
            )
            .order_by(ClinicalAlert.created_at.desc())
        ).all()
        urgent_title: dict[str, str] = {}
        warning_title: dict[str, str] = {}
        alert_counts: dict[str, int] = {}
        for pid, severity, title, _alert_type in alert_rows:
            alert_counts[pid] = alert_counts.get(pid, 0) + 1
            if severity == "urgent" and pid not in urgent_title:
                urgent_title[pid] = title
            elif severity == "warning" and pid not in warning_title:
                warning_title[pid] = title

        cutoff = datetime.now(timezone.utc) - timedelta(days=7)
        abnormal_rows = session.scalars(
            select(PatientVital.patient_id)
            .where(
                PatientVital.patient_id.in_(patient_ids),
                PatientVital.is_abnormal.is_(True),
                PatientVital.recorded_at >= cutoff,
            )
        ).all()
        abnormal_counts: dict[str, int] = {}
        for pid in abnormal_rows:
            abnormal_counts[pid] = abnormal_counts.get(pid, 0) + 1

        result: dict[str, tuple[str, int, str | None]] = {}
        for pid in patient_ids:
            score = 0
            reasons: list[str] = []
            if pid in urgent_title:
                score += 60
                reasons.append(f"Urgent: {urgent_title[pid]}")
            if pid in warning_title:
                score += 35
                reasons.append(f"Warning: {warning_title[pid]}")
            vital_count = abnormal_counts.get(pid, 0)
            if vital_count > 0:
                # 25 points for the first abnormal vital, +5 for each additional (up to +15).
                score += min(25 + (vital_count - 1) * 5, 40)
                label = "abnormal vital" if vital_count == 1 else "abnormal vitals"
                reasons.append(f"{vital_count} recent {label}")
            extra_alerts = alert_counts.get(pid, 0) - (
                (1 if pid in urgent_title else 0) + (1 if pid in warning_title else 0)
            )
            if extra_alerts > 0:
                score += min(extra_alerts * 5, 10)
            score = min(score, 100)
            if score >= 60:
                level = "urgent"
            elif score >= 25:
                level = "high"
            else:
                level = "normal"
            result[pid] = (level, score, " · ".join(reasons) if reasons else None)
        return result

    @staticmethod
    def _utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @classmethod
    def _utc_optional(cls, value: datetime | None) -> datetime | None:
        return cls._utc(value) if value is not None else None

    _RED_FLAG_KEYWORDS = (
        "chest pain",
        "shortness of breath",
        "difficulty breathing",
        "unconscious",
        "severe bleeding",
        "stroke",
        "suicidal",
        "seizure",
        "anaphylaxis",
    )

    @classmethod
    def assess_rule_based_urgency(
        cls,
        *,
        symptoms: list[str],
        severity: str,
        duration_days: int,
        worsening: bool,
        age: int | None = None,
        chronic_conditions: list[str] | None = None,
        vulnerable: bool = False,
    ) -> dict[str, object]:
        """Rule-based clinical urgency guidance; strictly decoupled from X-ray AI scores."""
        combined = " ".join(s.lower() for s in symptoms)
        matched_red_flags = [kw for kw in cls._RED_FLAG_KEYWORDS if kw in combined]
        reasons: list[str] = []

        if matched_red_flags:
            reasons.append(f"Clinician-defined red flags detected: {', '.join(matched_red_flags)}")
            return {
                "priority_level": "emergency",
                "emergency_care_recommended": True,
                "emergency_guidance": (
                    "Emergency symptoms detected. Seek immediate emergency medical care or call "
                    "local emergency services instead of waiting for a routine appointment."
                ),
                "reasons": reasons,
                "uses_ai_xray_scores": False,
                "disclaimer": (
                    "Rule-based appointment urgency guidance only; not clinically validated triage."
                ),
            }

        score = 0
        if severity == "severe":
            score += 45
            reasons.append("Severe symptom intensity reported")
        elif severity == "moderate":
            score += 20
            reasons.append("Moderate symptom intensity reported")
        else:
            reasons.append("Mild symptom intensity reported")

        if worsening:
            score += 20
            reasons.append("Symptoms reported as worsening")
        if duration_days >= 7:
            score += 15
            reasons.append("Symptoms persisting for 7+ days")
        if age is not None and (age >= 65 or age <= 5):
            score += 15
            reasons.append("Age-related vulnerability factor")
        if vulnerable or (chronic_conditions and len(chronic_conditions) > 0):
            score += 15
            reasons.append("Relevant medical history or vulnerability factor")

        if score >= 60:
            level = "urgent"
        elif score >= 35:
            level = "high"
        else:
            level = "standard"

        return {
            "priority_level": level,
            "emergency_care_recommended": False,
            "emergency_guidance": None,
            "reasons": reasons,
            "uses_ai_xray_scores": False,
            "disclaimer": (
                "Rule-based appointment urgency guidance only; not clinically validated triage."
            ),
        }
