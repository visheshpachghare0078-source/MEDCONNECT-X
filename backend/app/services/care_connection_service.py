"""Consent-based patient and doctor connection workflows."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import SessionLocal, init_db
from app.models.appointment import Appointment
from app.models.care_connection import CareConnection
from app.models.user import User
from app.repositories.care_connection_repository import CareConnectionRepository
from app.repositories.doctor_verification_repository import DoctorVerificationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.connections import ConnectionResponse
from app.services.audit_service import AuditService
from app.services.errors import ConflictError, ResourceNotFoundError
from app.services.notification_service import NotificationService


class CareConnectionService:
    @classmethod
    def initialize(cls) -> None:
        init_db()

    @classmethod
    def create_request(cls, patient: User, doctor_id: str) -> ConnectionResponse:
        cls.initialize()
        with SessionLocal() as session:
            users = UserRepository(session)
            doctor = users.get_by_id(doctor_id)
            if doctor is None or doctor.role != "doctor":
                raise ResourceNotFoundError("Verified doctor not found.")

            verifications = DoctorVerificationRepository(session)
            if not verifications.is_verified(doctor.id):
                raise ConflictError("Only verified doctors can receive connection requests.")

            connections = CareConnectionRepository(session)
            if connections.get_active_pair(patient.id, doctor.id):
                raise ConflictError("A pending or accepted connection already exists.")

            connection_id = str(uuid4())
            AuditService.record(
                session,
                actor_user_id=patient.id,
                action="care_connection.requested",
                resource_type="care_connection",
                resource_id=connection_id,
            )
            try:
                connection = connections.create(
                    connection_id=connection_id,
                    patient_id=patient.id,
                    doctor_id=doctor.id,
                )
            except IntegrityError as exc:
                session.rollback()
                raise ConflictError("A pending or accepted connection already exists.") from exc
            response = cls._response(session, connection)

        NotificationService.send_to_user(
            doctor_id,
            title="New connection request",
            body="A patient has requested to connect with you.",
            event="connection_request",
        )
        return response

    @classmethod
    def list_incoming(
        cls,
        doctor: User,
        *,
        limit: int = 50,
        after_requested_at: datetime | None = None,
        after_connection_id: str | None = None,
    ) -> list[ConnectionResponse]:
        cls.initialize()
        with SessionLocal() as session:
            if not DoctorVerificationRepository(session).is_verified(doctor.id):
                raise ConflictError("Doctor verification is required to review connection requests.")
            connections = CareConnectionRepository(session).list_incoming(
                doctor.id,
                limit=limit,
                after_requested_at=after_requested_at,
                after_connection_id=after_connection_id,
            )
            response = [cls._response(session, connection) for connection in connections]
            AuditService.record(
                session,
                actor_user_id=doctor.id,
                action="care_connection.queue_read",
                resource_type="care_connection_queue",
            )
            session.commit()
            return response

    @classmethod
    def list_outgoing(
        cls,
        patient: User,
        *,
        limit: int = 50,
        before_requested_at: datetime | None = None,
        before_connection_id: str | None = None,
    ) -> list[ConnectionResponse]:
        cls.initialize()
        with SessionLocal() as session:
            connections = CareConnectionRepository(session).list_outgoing(
                patient.id,
                limit=limit,
                before_requested_at=before_requested_at,
                before_connection_id=before_connection_id,
            )
            response = [cls._response(session, connection) for connection in connections]
            AuditService.record(
                session,
                actor_user_id=patient.id,
                action="care_connection.requests_read",
                resource_type="care_connection_collection",
                resource_id=patient.id,
            )
            session.commit()
            return response

    @classmethod
    def respond(
        cls,
        doctor: User,
        request_id: str,
        decision: str,
    ) -> ConnectionResponse:
        cls.initialize()
        patient_id: str | None = None
        with SessionLocal() as session:
            repository = CareConnectionRepository(session)
            connection = repository.get_by_id(request_id)
            if connection is None or connection.doctor_id != doctor.id:
                raise ResourceNotFoundError("Connection request not found.")
            if connection.status != "pending":
                raise ConflictError("Only pending connection requests can be answered.")
            if decision == "accepted" and not DoctorVerificationRepository(session).is_verified(doctor.id):
                raise ConflictError("Doctor verification is required to accept connection requests.")
            AuditService.record(
                session,
                actor_user_id=doctor.id,
                action=f"care_connection.{decision}",
                resource_type="care_connection",
                resource_id=connection.id,
            )
            connection = repository.update_status(
                connection,
                status=decision,
                actor_id=doctor.id,
            )
            response = cls._response(session, connection)
            patient_id = connection.patient_id

        if patient_id is not None:
            NotificationService.send_to_user(
                patient_id,
                title=(
                    "Connection request accepted"
                    if decision == "accepted"
                    else "Connection request update"
                ),
                body=(
                    "Your doctor accepted your connection request."
                    if decision == "accepted"
                    else "Your doctor could not accept your connection request."
                ),
                event=(
                    "connection_accepted"
                    if decision == "accepted"
                    else "connection_rejected"
                ),
            )
        return response

    @classmethod
    def list_for_user(
        cls,
        user: User,
        *,
        limit: int = 50,
        before_requested_at: datetime | None = None,
        before_connection_id: str | None = None,
    ) -> list[ConnectionResponse]:
        cls.initialize()
        with SessionLocal() as session:
            connections = CareConnectionRepository(session).list_for_user(
                user.id,
                limit=limit,
                before_requested_at=before_requested_at,
                before_connection_id=before_connection_id,
            )
            response = [cls._response(session, connection) for connection in connections]
            AuditService.record(
                session,
                actor_user_id=user.id,
                action="care_connection.collection_read",
                resource_type="care_connection_collection",
                resource_id=user.id,
            )
            session.commit()
            return response

    @classmethod
    def revoke(cls, user: User, connection_id: str) -> ConnectionResponse:
        cls.initialize()
        with SessionLocal() as session:
            repository = CareConnectionRepository(session)
            connection = repository.get_by_id(connection_id)
            if connection is None or user.id not in {connection.patient_id, connection.doctor_id}:
                raise ResourceNotFoundError("Connection not found.")
            if connection.status not in {"pending", "accepted"}:
                raise ConflictError("Only pending or accepted connections can be revoked.")
            appointment_ids = [
                item.id
                for item in session.query(Appointment)
                .filter(
                    Appointment.connection_id == connection.id,
                    Appointment.status.in_(("pending", "confirmed")),
                )
                .all()
            ]
            if appointment_ids:
                for appointment_id in appointment_ids:
                    AuditService.record(
                        session,
                        actor_user_id=user.id,
                        action="appointment.cancelled",
                        resource_type="appointment",
                        resource_id=appointment_id,
                    )
                session.query(Appointment).filter(Appointment.id.in_(appointment_ids)).update(
                    {
                        Appointment.status: "cancelled",
                        Appointment.cancelled_at: datetime.now(timezone.utc),
                    },
                    synchronize_session=False,
                )
            AuditService.record(
                session,
                actor_user_id=user.id,
                action="care_connection.revoked",
                resource_type="care_connection",
                resource_id=connection.id,
            )
            connection = repository.update_status(
                connection,
                status="revoked",
                actor_id=user.id,
            )
            response = cls._response(session, connection)
            other_user_id = connection.doctor_id if user.id == connection.patient_id else connection.patient_id
        NotificationService.send_to_user(
            other_user_id,
            title="Care connection closed",
            body=(
                "A care connection ended and its appointments were cancelled."
                if appointment_ids
                else "A care connection with you was closed."
            ),
            event="connection_revoked",
        )
        return response

    @staticmethod
    def _response(session: Session, connection: CareConnection) -> ConnectionResponse:
        users = UserRepository(session)
        patient = users.get_by_id(connection.patient_id)
        doctor = users.get_by_id(connection.doctor_id)
        if patient is None or doctor is None:
            raise ResourceNotFoundError("Connection participant not found.")
        verification = DoctorVerificationRepository(session).get_latest_for_doctor(doctor.id)
        specialty = verification.specialty if verification else ""
        return ConnectionResponse(
            id=connection.id,
            patient_id=patient.id,
            patient_name=patient.full_name or "Patient",
            doctor_id=doctor.id,
            doctor_name=doctor.full_name or "Doctor",
            specialty=specialty,
            status=connection.status,
            requested_at=connection.requested_at,
            responded_at=connection.responded_at,
            revoked_at=connection.revoked_at,
            closed_by_user_id=connection.closed_by_user_id,
        )
