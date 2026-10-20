"""Use cases for patient-owned medical records."""

from __future__ import annotations

from datetime import date, datetime
from uuid import uuid4

from sqlalchemy.orm import Session

from app.db.session import SessionLocal, init_db
from app.models.care_connection import CareConnection
from app.models.medical_record import MedicalRecord
from app.models.user import User
from app.repositories.medical_record_repository import MedicalRecordRepository
from app.schemas.medical_records import MedicalRecordCreate, MedicalRecordResponse
from app.services.audit_service import AuditService
from app.services.errors import ResourceNotFoundError


class MedicalRecordService:
    @classmethod
    def create(
        cls, patient: User, payload: MedicalRecordCreate
    ) -> MedicalRecordResponse:
        init_db()
        with SessionLocal() as session:
            record = MedicalRecord(
                id=str(uuid4()),
                patient_id=patient.id,
                title=payload.title,
                category=payload.category,
                recorded_on=payload.recorded_on,
                notes=payload.notes,
            )
            AuditService.record(
                session,
                actor_user_id=patient.id,
                action="medical_record.created",
                resource_type="medical_record",
                resource_id=record.id,
            )
            MedicalRecordRepository(session).create(record)
            return cls._response(record)

    @classmethod
    def list_for_patient(
        cls,
        patient: User,
        *,
        limit: int,
        before_recorded_on: date | None = None,
        before_created_at: datetime | None = None,
        before_record_id: str | None = None,
    ) -> list[MedicalRecordResponse]:
        init_db()
        with SessionLocal() as session:
            records = MedicalRecordRepository(session).list_for_patient(
                patient.id,
                limit=limit,
                before_recorded_on=before_recorded_on,
                before_created_at=before_created_at,
                before_record_id=before_record_id,
            )
            response = [cls._response(record) for record in records]
            AuditService.record(
                session,
                actor_user_id=patient.id,
                action="medical_record.collection_read",
                resource_type="medical_record_collection",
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
        limit: int,
        before_recorded_on: date | None = None,
        before_created_at: datetime | None = None,
        before_record_id: str | None = None,
    ) -> list[MedicalRecordResponse]:
        init_db()
        with SessionLocal() as session:
            connection = session.get(CareConnection, connection_id)
            if (
                connection is None
                or connection.status != "accepted"
                or connection.doctor_id != doctor.id
            ):
                # Keep access to another patient's records indistinguishable from missing.
                raise ResourceNotFoundError("Active care connection not found.")
            records = MedicalRecordRepository(session).list_for_patient(
                connection.patient_id,
                limit=limit,
                before_recorded_on=before_recorded_on,
                before_created_at=before_created_at,
                before_record_id=before_record_id,
            )
            response = [cls._response(record) for record in records]
            AuditService.record(
                session,
                actor_user_id=doctor.id,
                action="medical_record.collection_read",
                resource_type="medical_record_collection",
                resource_id=connection.patient_id,
            )
            session.commit()
            return response

    @staticmethod
    def _response(record: MedicalRecord) -> MedicalRecordResponse:
        return MedicalRecordResponse(
            id=record.id,
            patient_id=record.patient_id,
            title=record.title,
            category=record.category,
            recorded_on=record.recorded_on,
            notes=record.notes,
            created_at=record.created_at,
        )
