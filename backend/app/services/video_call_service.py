"""Create appointment-scoped ZEGOCLOUD video sessions."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256

from app.core.config import settings
from app.db.session import SessionLocal, init_db
from app.models.appointment import Appointment
from app.models.care_connection import CareConnection
from app.models.user import User
from app.schemas.video_calls import VideoCallSessionResponse
from app.services.audit_service import AuditService
from app.services.errors import ResourceNotFoundError, VideoCallUnavailableError


class VideoCallService:
    _join_early_by = timedelta(minutes=15)
    _join_late_by = timedelta(minutes=30)

    @classmethod
    def create_session(cls, user: User, appointment_id: str) -> VideoCallSessionResponse:
        init_db()
        with SessionLocal() as session:
            appointment = session.get(Appointment, appointment_id)
            if appointment is None or user.id not in {appointment.patient_id, appointment.doctor_id}:
                raise ResourceNotFoundError("Appointment not found.")
            if appointment.status != "confirmed":
                raise VideoCallUnavailableError(
                    "Video calls are available for confirmed appointments only."
                )

            connection = session.get(CareConnection, appointment.connection_id)
            if connection is None or connection.status != "accepted":
                raise VideoCallUnavailableError("This care connection is no longer active.")

            starts_at = cls._utc(appointment.starts_at)
            ends_at = cls._utc(appointment.ends_at)
            now = datetime.now(timezone.utc)
            join_after = starts_at - cls._join_early_by
            expires_at = ends_at + cls._join_late_by
            if now < join_after or now >= expires_at:
                raise VideoCallUnavailableError(
                    "Join is available 15 minutes before the appointment until 30 minutes after it ends."
                )

            if not settings.zego_app_id or not settings.zego_app_sign:
                raise VideoCallUnavailableError(
                    "Video calling is not configured on the server."
                )

            AuditService.record(
                session,
                actor_user_id=user.id,
                action="video_session.requested",
                resource_type="appointment",
                resource_id=appointment.id,
            )
            session.commit()

        room_name = cls._room_name(appointment.id)
        return VideoCallSessionResponse(
            call_id=room_name,
            url=f"zego://room/{room_name}",
            token="",
            expires_at=expires_at,
        )

    @staticmethod
    def _room_name(appointment_id: str) -> str:
        digest = sha256(appointment_id.encode("utf-8")).hexdigest()[:32]
        return f"mcx-{digest}"

    @staticmethod
    def _utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
