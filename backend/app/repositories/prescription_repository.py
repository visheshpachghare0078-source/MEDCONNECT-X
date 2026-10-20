"""Persistence operations for medication prescriptions."""

from sqlalchemy.orm import Session

from app.models.prescription import Prescription


class PrescriptionRepository:
    def __init__(self, session: Session):
        self.session = session

    def list_for_patient(self, patient_id: str) -> list[Prescription]:
        return (
            self.session.query(Prescription)
            .filter(Prescription.patient_id == patient_id)
            .order_by(Prescription.created_at.desc(), Prescription.id.desc())
            .all()
        )

    def list_for_connection(self, connection_id: str) -> list[Prescription]:
        return (
            self.session.query(Prescription)
            .filter(Prescription.connection_id == connection_id)
            .order_by(Prescription.created_at.desc(), Prescription.id.desc())
            .all()
        )

    def create(self, prescription: Prescription) -> Prescription:
        self.session.add(prescription)
        self.session.commit()
        self.session.refresh(prescription)
        return prescription
