"""Persistence operations for patient medical records."""

from datetime import date, datetime

from sqlalchemy.orm import Session

from app.models.medical_record import MedicalRecord


class MedicalRecordRepository:
    def __init__(self, session: Session):
        self.session = session

    def list_for_patient(
        self,
        patient_id: str,
        *,
        limit: int,
        before_recorded_on: date | None = None,
        before_created_at: datetime | None = None,
        before_record_id: str | None = None,
    ) -> list[MedicalRecord]:
        query = self.session.query(MedicalRecord).filter(
            MedicalRecord.patient_id == patient_id
        )
        if (
            before_recorded_on is not None
            and before_created_at is not None
            and before_record_id is not None
        ):
            query = query.filter(
                (MedicalRecord.recorded_on < before_recorded_on)
                | (
                    (MedicalRecord.recorded_on == before_recorded_on)
                    & (MedicalRecord.created_at < before_created_at)
                )
                | (
                    (MedicalRecord.recorded_on == before_recorded_on)
                    & (MedicalRecord.created_at == before_created_at)
                    & (MedicalRecord.id < before_record_id)
                )
            )
        return query.order_by(
            MedicalRecord.recorded_on.desc(),
            MedicalRecord.created_at.desc(),
            MedicalRecord.id.desc(),
        ).limit(limit).all()

    def create(self, record: MedicalRecord) -> MedicalRecord:
        self.session.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record
