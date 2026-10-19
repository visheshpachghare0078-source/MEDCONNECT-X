"""Use cases for patient-owned medical records."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy.orm import Session

from app.db.session import SessionLocal, init_db
from app.models.care_connection import CareConnection
from app.models.medical_record import MedicalRecord
from app.models.user import User
from app.repositories.medical_record_repository import MedicalRecordRepository
from app.schemas.medical_records import MedicalRecordCreate, MedicalRecordResponse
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
            MedicalRecordRepository(session).create(record)
            return cls._response(record)

    @classmethod
    def list_for_patient(cls, patient: User) -> list[MedicalRecordResponse]:
        init_db()
        with SessionLocal() as session:
            records = MedicalRecordRepository(session).list_for_patient(patient.id)
            return [cls._response(record) for record in records]

    @classmethod
    def list_for_connection(
        cls, doctor: User, connection_id: str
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
                connection.patient_id
            )
            return [cls._response(record) for record in records]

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
