"""Persistence operations for patient and doctor connections."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.care_connection import CareConnection


class CareConnectionRepository:
    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, connection_id: str) -> CareConnection | None:
        return self.session.query(CareConnection).filter(CareConnection.id == connection_id).first()

    def get_active_pair(self, patient_id: str, doctor_id: str) -> CareConnection | None:
        return (
            self.session.query(CareConnection)
            .filter(
                CareConnection.patient_id == patient_id,
                CareConnection.doctor_id == doctor_id,
                CareConnection.status.in_(("pending", "accepted")),
            )
            .first()
        )

    def create(self, *, connection_id: str, patient_id: str, doctor_id: str) -> CareConnection:
        connection = CareConnection(
            id=connection_id,
            patient_id=patient_id,
            doctor_id=doctor_id,
        )
        self.session.add(connection)
        self.session.commit()
        self.session.refresh(connection)
        return connection

    def list_incoming(self, doctor_id: str) -> list[CareConnection]:
        return (
            self.session.query(CareConnection)
            .filter(CareConnection.doctor_id == doctor_id, CareConnection.status == "pending")
            .order_by(CareConnection.requested_at.asc())
            .all()
        )

    def list_outgoing(self, patient_id: str) -> list[CareConnection]:
        return (
            self.session.query(CareConnection)
            .filter(CareConnection.patient_id == patient_id)
            .order_by(CareConnection.requested_at.desc())
            .all()
        )

    def list_for_user(self, user_id: str) -> list[CareConnection]:
        return (
            self.session.query(CareConnection)
            .filter(
                or_(CareConnection.patient_id == user_id, CareConnection.doctor_id == user_id),
                CareConnection.status == "accepted",
            )
            .order_by(CareConnection.requested_at.desc())
            .all()
        )

    def update_status(
        self,
        connection: CareConnection,
        *,
        status: str,
        actor_id: str,
    ) -> CareConnection:
        now = datetime.now(timezone.utc)
        connection.status = status
        if status in {"accepted", "rejected"}:
            connection.responded_at = now
        if status == "revoked":
            connection.revoked_at = now
            connection.closed_by_user_id = actor_id
        self.session.commit()
        self.session.refresh(connection)
        return connection
