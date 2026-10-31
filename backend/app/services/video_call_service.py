"""Create short-lived, appointment-scoped Daily video sessions."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256

import httpx

from app.core.config import settings
from app.db.session import SessionLocal, init_db
from app.models.appointment import Appointment
from app.models.care_connection import CareConnection
from app.models.user import User
from app.schemas.video_calls import VideoCallSessionResponse
from app.services.audit_service import AuditService
from app.services.errors import ResourceNotFoundError, VideoCallUnavailableError, VideoProviderError


class VideoCallService:
    _api_base = "https://api.daily.co/v1"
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
                raise VideoCallUnavailableError("Video calls are available for confirmed appointments only.")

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

            AuditService.record(
                session,
                actor_user_id=user.id,
                action="video_session.requested",
                resource_type="appointment",
                resource_id=appointment.id,
            )
            session.commit()
            participant_name = user.full_name or ("Patient" if user.role == "patient" else "Doctor")
            room_name = cls._room_name(appointment.id)

        if not settings.daily_api_key:
            # ZEGOCLOUD session provider
            return VideoCallSessionResponse(
                url=f"zego://room/{room_name}",
                token=f"zego-{appointment.id}",
                expires_at=expires_at,
            )

        room_url = cls._get_or_create_room(room_name, join_after, expires_at)
        token = cls._create_meeting_token(
            room_name=room_name,
            user_id=user.id,
            user_name=participant_name,
            join_after=join_after,
            expires_at=expires_at,
        )
        return VideoCallSessionResponse(url=room_url, token=token, expires_at=expires_at)

    @classmethod
    def _get_or_create_room(
        cls,
        room_name: str,
        join_after: datetime,
        expires_at: datetime,
    ) -> str:
        headers = cls._headers()
        try:
            with httpx.Client(timeout=15) as client:
                existing = client.get(f"{cls._api_base}/rooms/{room_name}", headers=headers)
                if existing.status_code == httpx.codes.OK:
                    return str(existing.json()["url"])
                if existing.status_code != httpx.codes.NOT_FOUND:
                    existing.raise_for_status()

                response = client.post(
                    f"{cls._api_base}/rooms",
                    headers=headers,
                    json={
                        "name": room_name,
                        "privacy": "private",
                        "properties": {
                            "nbf": int(join_after.timestamp()),
                            "exp": int(expires_at.timestamp()),
                            "max_participants": 2,
                            "enable_chat": False,
                            "enable_screenshare": False,
                            "start_video_off": False,
                            "start_audio_off": False,
                            "eject_at_room_exp": True,
                        },
                    },
                )
                if response.is_error:
                    # Two participants may request a session at nearly the same time.
                    existing = client.get(f"{cls._api_base}/rooms/{room_name}", headers=headers)
                    if existing.status_code == httpx.codes.OK:
                        return str(existing.json()["url"])
                response.raise_for_status()
                return str(response.json()["url"])
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            raise VideoProviderError("The video provider could not prepare this call.") from exc

    @classmethod
    def _create_meeting_token(
        cls,
        *,
        room_name: str,
        user_id: str,
        user_name: str,
        join_after: datetime,
        expires_at: datetime,
    ) -> str:
        try:
            with httpx.Client(timeout=15) as client:
                response = client.post(
                    f"{cls._api_base}/meeting-tokens",
                    headers=cls._headers(),
                    json={
                        "properties": {
                            "room_name": room_name,
                            "user_id": user_id,
                            "user_name": user_name[:128],
                            "nbf": int(join_after.timestamp()),
                            "exp": int(expires_at.timestamp()),
                            "eject_at_token_exp": True,
                            "is_owner": False,
                            "enable_screenshare": False,
                            "enable_prejoin_ui": True,
                        }
                    },
                )
                response.raise_for_status()
                token = response.json().get("token")
                if not isinstance(token, str) or not token:
                    raise VideoProviderError("The video provider returned an invalid join token.")
                return token
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            raise VideoProviderError("The video provider could not authorize this call.") from exc

    @classmethod
    def _headers(cls) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {settings.daily_api_key}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _room_name(appointment_id: str) -> str:
        digest = sha256(appointment_id.encode("utf-8")).hexdigest()[:32]
        return f"mcx-{digest}"

    @staticmethod
    def _utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
