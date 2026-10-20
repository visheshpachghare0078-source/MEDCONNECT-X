"""Persistence operations for medication prescriptions."""

from datetime import datetime

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.models.prescription import Prescription


class PrescriptionRepository:
    def __init__(self, session: Session):
        self.session = session

    def list_for_patient(
        self,
        patient_id: str,
        *,
        limit: int,
        before_created_at: datetime | None,
        before_prescription_id: str | None,
    ) -> list[Prescription]:
        query = self.session.query(Prescription).filter(
            Prescription.patient_id == patient_id
        )
        if before_created_at is not None and before_prescription_id is not None:
            query = query.filter(
                or_(
                    Prescription.created_at < before_created_at,
                    and_(
                        Prescription.created_at == before_created_at,
                        Prescription.id < before_prescription_id,
                    ),
                )
            )
        return (
            query.order_by(Prescription.created_at.desc(), Prescription.id.desc())
            .limit(limit)
            .all()
        )

    def list_for_connection(
        self,
        connection_id: str,
        *,
        limit: int,
        before_created_at: datetime | None,
        before_prescription_id: str | None,
    ) -> list[Prescription]:
        query = self.session.query(Prescription).filter(
            Prescription.connection_id == connection_id
        )
        if before_created_at is not None and before_prescription_id is not None:
            query = query.filter(
                or_(
                    Prescription.created_at < before_created_at,
                    and_(
                        Prescription.created_at == before_created_at,
                        Prescription.id < before_prescription_id,
                    ),
                )
            )
        return (
            query.order_by(Prescription.created_at.desc(), Prescription.id.desc())
            .limit(limit)
            .all()
        )

    def create(self, prescription: Prescription) -> Prescription:
        self.session.add(prescription)
        self.session.commit()
        self.session.refresh(prescription)
        return prescription
