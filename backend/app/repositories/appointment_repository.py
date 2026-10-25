"""Persistence operations for appointment scheduling."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.models.appointment import Appointment


class AppointmentRepository:
    def __init__(self, session: Session):
        self.session = session

    def get_by_id(
        self, appointment_id: str, *, for_update: bool = False
    ) -> Appointment | None:
        query = self.session.query(Appointment)
        if for_update:
            query = query.populate_existing().with_for_update()
        return query.filter(Appointment.id == appointment_id).one_or_none()

    def create(self, appointment: Appointment) -> Appointment:
        self.session.add(appointment)
        self.session.commit()
        self.session.refresh(appointment)
        return appointment

    def list_for_user(
        self,
        user_id: str,
        *,
        limit: int,
        after_starts_at: datetime | None,
        after_created_at: datetime | None,
        after_appointment_id: str | None,
    ) -> list[Appointment]:
        query = self.session.query(Appointment).filter(
            or_(Appointment.patient_id == user_id, Appointment.doctor_id == user_id)
        )
        cursor_values = (after_starts_at, after_created_at, after_appointment_id)
        if any(value is not None for value in cursor_values) and not all(
            value is not None for value in cursor_values
        ):
            raise ValueError("Appointment pagination cursor must be complete.")
        if after_starts_at is not None and after_created_at is not None and after_appointment_id is not None:
            query = query.filter(
                or_(
                    Appointment.starts_at > after_starts_at,
                    and_(
                        Appointment.starts_at == after_starts_at,
                        Appointment.created_at > after_created_at,
                    ),
                    and_(
                        Appointment.starts_at == after_starts_at,
                        Appointment.created_at == after_created_at,
                        Appointment.id > after_appointment_id,
                    ),
                )
            )
        return (
            query.order_by(
                Appointment.starts_at.asc(),
                Appointment.created_at.asc(),
                Appointment.id.asc(),
            )
            .limit(limit)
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
