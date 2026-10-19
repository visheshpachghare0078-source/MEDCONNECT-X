"""Persistence operations for appointment scheduling."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.appointment import Appointment


class AppointmentRepository:
    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, appointment_id: str) -> Appointment | None:
        return self.session.get(Appointment, appointment_id)

    def create(self, appointment: Appointment) -> Appointment:
        self.session.add(appointment)
        self.session.commit()
        self.session.refresh(appointment)
        return appointment

    def list_for_user(self, user_id: str) -> list[Appointment]:
        return (
            self.session.query(Appointment)
            .filter(or_(Appointment.patient_id == user_id, Appointment.doctor_id == user_id))
            .order_by(Appointment.starts_at.asc(), Appointment.created_at.asc())
            .all()
        )

    def doctor_has_conflict(
        self,
        doctor_id: str,
        starts_at: datetime,
        ends_at: datetime,
        *,
        exclude_id: str,
    ) -> bool:
        return (
            self.session.query(Appointment.id)
            .filter(
                Appointment.doctor_id == doctor_id,
                Appointment.status == "confirmed",
                Appointment.id != exclude_id,
                Appointment.starts_at < ends_at,
                Appointment.ends_at > starts_at,
            )
            .first()
            is not None
        )
