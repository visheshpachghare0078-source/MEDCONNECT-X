"""Use cases for prescriptions shared between connected doctors and patients."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.db.session import SessionLocal, init_db
from app.models.care_connection import CareConnection
from app.models.prescription import Prescription
from app.models.user import User
from app.repositories.prescription_repository import PrescriptionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.prescriptions import PrescriptionCreate, PrescriptionResponse
from app.services.audit_service import AuditService
from app.services.errors import ResourceNotFoundError
from app.services.notification_service import NotificationService


class PrescriptionService:
    @classmethod
    def create_for_connection(
        cls,
        doctor: User,
        connection_id: str,
        payload: PrescriptionCreate,
    ) -> PrescriptionResponse:
        init_db()
        with SessionLocal() as session:
            connection = cls._require_active_connection(session, doctor.id, connection_id)
            prescription = Prescription(
                id=str(uuid4()),
                connection_id=connection.id,
                patient_id=connection.patient_id,
                doctor_id=connection.doctor_id,
                medication_name=payload.medication_name,
                dosage=payload.dosage,
                route=payload.route,
                frequency=payload.frequency,
                start_date=payload.start_date,
                end_date=payload.end_date,
                instructions=payload.instructions,
            )
            AuditService.record(
                session,
                actor_user_id=doctor.id,
                action="prescription.created",
                resource_type="prescription",
                resource_id=prescription.id,
            )
            PrescriptionRepository(session).create(prescription)
            response = cls._response(session, prescription)

        NotificationService.send_to_user(
            response.patient_id,
            title="Prescription added",
            body="Your doctor added a prescription to your medication records.",
            event="prescription_created",
        )
        return response

    @classmethod
    def list_for_patient(
        cls,
        patient: User,
        *,
        limit: int = 50,
        before_created_at: datetime | None = None,
        before_prescription_id: str | None = None,
    ) -> list[PrescriptionResponse]:
        init_db()
        with SessionLocal() as session:
            records = PrescriptionRepository(session).list_for_patient(
                patient.id,
                limit=limit,
                before_created_at=before_created_at,
                before_prescription_id=before_prescription_id,
            )
            response = [cls._response(session, record) for record in records]
            AuditService.record(
                session,
                actor_user_id=patient.id,
                action="prescription.collection_read",
                resource_type="prescription_collection",
                resource_id=patient.id,
            )
            session.commit()
            return response

    @classmethod
    def list_for_connection(
        cls,
        doctor: User,
        connection_id: str,
        *,
        limit: int = 50,
        before_created_at: datetime | None = None,
        before_prescription_id: str | None = None,
    ) -> list[PrescriptionResponse]:
        init_db()
        with SessionLocal() as session:
            connection = cls._require_active_connection(session, doctor.id, connection_id)
            records = PrescriptionRepository(session).list_for_connection(
                connection_id,
                limit=limit,
                before_created_at=before_created_at,
                before_prescription_id=before_prescription_id,
            )
            response = [cls._response(session, record) for record in records]
            AuditService.record(
                session,
                actor_user_id=doctor.id,
                action="prescription.collection_read",
                resource_type="prescription_collection",
                resource_id=connection.patient_id,
            )
            session.commit()
            return response

    @staticmethod
    def _require_active_connection(
        session: Session,
        doctor_id: str,
        connection_id: str,
    ) -> CareConnection:
        connection = session.get(CareConnection, connection_id)
        if (
            connection is None
            or connection.status != "accepted"
            or connection.doctor_id != doctor_id
        ):
            raise ResourceNotFoundError("Active care connection not found.")
        return connection

    @staticmethod
    def _response(session: Session, prescription: Prescription) -> PrescriptionResponse:
        users = UserRepository(session)
        patient = users.get_by_id(prescription.patient_id)
        doctor = users.get_by_id(prescription.doctor_id)
        if patient is None or doctor is None:
            raise ResourceNotFoundError("Prescription participant not found.")
        created_at = prescription.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        return PrescriptionResponse(
            id=prescription.id,
            connection_id=prescription.connection_id,
            patient_id=patient.id,
            patient_name=patient.full_name or "Patient",
            doctor_id=doctor.id,
            doctor_name=doctor.full_name or "Doctor",
            medication_name=prescription.medication_name,
            dosage=prescription.dosage,
            route=prescription.route,
            frequency=prescription.frequency,
            start_date=prescription.start_date,
            end_date=prescription.end_date,
            instructions=prescription.instructions,
            created_at=created_at.astimezone(timezone.utc),
        )
