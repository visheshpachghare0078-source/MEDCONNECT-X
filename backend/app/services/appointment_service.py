"""Use cases for patient-proposed appointment scheduling."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.db.session import SessionLocal, init_db
from app.models.appointment import Appointment
from app.models.care_connection import CareConnection
from app.models.user import User
from app.repositories.appointment_repository import AppointmentRepository
from app.repositories.doctor_verification_repository import DoctorVerificationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.appointments import AppointmentCreate, AppointmentResponse
from app.services.audit_service import AuditService
from app.services.errors import ConflictError, ResourceNotFoundError
from app.services.notification_service import NotificationService


class AppointmentService:
    @classmethod
    def create(cls, patient: User, payload: AppointmentCreate) -> AppointmentResponse:
        cls.initialize()
        with SessionLocal() as session:
            connection = session.get(CareConnection, payload.connection_id)
            if connection is None or connection.patient_id != patient.id:
                raise ResourceNotFoundError("Care connection not found.")
            if connection.status != "accepted":
                raise ConflictError("Appointments require an active care connection.")

            appointment = Appointment(
                id=str(uuid4()),
                connection_id=connection.id,
                patient_id=connection.patient_id,
                doctor_id=connection.doctor_id,
                starts_at=payload.starts_at,
                ends_at=payload.ends_at,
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
            appointment = repository.get_by_id(appointment_id)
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
                raise ConflictError("This time overlaps another confirmed appointment.")

            appointment.status = decision
            appointment.responded_at = datetime.now(timezone.utc)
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
    def cancel(cls, user: User, appointment_id: str) -> AppointmentResponse:
        cls.initialize()
        with SessionLocal() as session:
            repository = AppointmentRepository(session)
            appointment = repository.get_by_id(appointment_id)
            if appointment is None or user.id not in {appointment.patient_id, appointment.doctor_id}:
                raise ResourceNotFoundError("Appointment not found.")
            if appointment.status not in {"pending", "confirmed"}:
                raise ConflictError("Only pending or confirmed appointments can be cancelled.")
            appointment.status = "cancelled"
            appointment.cancelled_at = datetime.now(timezone.utc)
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
            status=appointment.status,
            created_at=AppointmentService._utc(appointment.created_at),
            responded_at=AppointmentService._utc_optional(appointment.responded_at),
            cancelled_at=AppointmentService._utc_optional(appointment.cancelled_at),
        )

    @staticmethod
    def _utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @classmethod
    def _utc_optional(cls, value: datetime | None) -> datetime | None:
        return cls._utc(value) if value is not None else None
