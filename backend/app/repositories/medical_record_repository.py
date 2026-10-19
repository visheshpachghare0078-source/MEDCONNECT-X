"""Persistence operations for patient medical records."""

from sqlalchemy.orm import Session

from app.models.medical_record import MedicalRecord


class MedicalRecordRepository:
    def __init__(self, session: Session):
        self.session = session

    def list_for_patient(self, patient_id: str) -> list[MedicalRecord]:
        return (
            self.session.query(MedicalRecord)
            .filter(MedicalRecord.patient_id == patient_id)
            .order_by(MedicalRecord.recorded_on.desc(), MedicalRecord.created_at.desc())
            .all()
        )

    def create(self, record: MedicalRecord) -> MedicalRecord:
        self.session.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record
