from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.core.config import settings
from app.models.user import User
from app.services.errors import VideoCallUnavailableError
from app.services.video_call_service import VideoCallService


class _Session:
    def __init__(self, appointment, connection):
        self.appointment = appointment
        self.connection = connection
        self.committed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def get(self, model, identifier):
        if model.__name__ == "Appointment":
            return self.appointment if identifier == self.appointment.id else None
        if model.__name__ == "CareConnection":
            return self.connection if identifier == self.connection.id else None
        return None

    def commit(self):
        self.committed = True


def _appointment(now: datetime, status: str = "confirmed"):
    return SimpleNamespace(
        id="appointment-video-test",
        patient_id="patient-video-test",
        doctor_id="doctor-video-test",
        connection_id="connection-video-test",
        starts_at=now - timedelta(minutes=5),
        ends_at=now + timedelta(minutes=25),
        status=status,
    )


def test_create_session_returns_stable_appointment_scoped_call_id(monkeypatch):
    now = datetime.now(timezone.utc)
    appointment = _appointment(now)
    connection = SimpleNamespace(id=appointment.connection_id, status="accepted")
    session = _Session(appointment, connection)
    monkeypatch.setattr(
        "app.services.video_call_service.init_db", lambda: None
    )
    monkeypatch.setattr(
        "app.services.video_call_service.SessionLocal", lambda: session
    )
    monkeypatch.setattr(
        "app.services.video_call_service.AuditService.record",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(settings, "zego_app_id", 123)
    monkeypatch.setattr(settings, "zego_app_sign", "test-sign")

    response = VideoCallService.create_session(
        User(id=appointment.patient_id), appointment.id
    )

    assert response.call_id == VideoCallService._room_name(appointment.id)
    assert response.url == f"zego://room/{response.call_id}"
    assert response.token == ""
    assert session.committed is True


def test_create_session_rejects_outside_join_window(monkeypatch):
    now = datetime.now(timezone.utc)
    appointment = _appointment(now + VideoCallService._join_early_by + timedelta(minutes=10))
    connection = SimpleNamespace(id=appointment.connection_id, status="accepted")
    monkeypatch.setattr(
        "app.services.video_call_service.init_db", lambda: None
    )
    monkeypatch.setattr(
        "app.services.video_call_service.SessionLocal",
        lambda: _Session(appointment, connection),
    )
    monkeypatch.setattr(settings, "zego_app_id", 123)
    monkeypatch.setattr(settings, "zego_app_sign", "test-sign")

    with pytest.raises(VideoCallUnavailableError, match="Join is available"):
        VideoCallService.create_session(
            User(id=appointment.patient_id), appointment.id
        )


def test_create_session_rejects_when_provider_is_not_configured(monkeypatch):
    now = datetime.now(timezone.utc)
    appointment = _appointment(now)
    connection = SimpleNamespace(id=appointment.connection_id, status="accepted")
    monkeypatch.setattr(
        "app.services.video_call_service.init_db", lambda: None
    )
    monkeypatch.setattr(
        "app.services.video_call_service.SessionLocal",
        lambda: _Session(appointment, connection),
    )
    monkeypatch.setattr(settings, "zego_app_id", None)
    monkeypatch.setattr(settings, "zego_app_sign", None)

    with pytest.raises(VideoCallUnavailableError, match="not configured"):
        VideoCallService.create_session(
            User(id=appointment.patient_id), appointment.id
        )
