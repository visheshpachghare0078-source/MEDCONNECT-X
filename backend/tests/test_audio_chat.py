"""Tests for voice/audio messages inside care-connection chat."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.care_connection import CareConnection
from app.models.chat_message import ChatMessage
from app.models.rate_limit_bucket import RateLimitBucket
from app.models.user import User

client = TestClient(app)


def setup_function() -> None:
    init_db()
    with SessionLocal() as session:
        session.query(ChatMessage).delete(synchronize_session=False)
        session.query(CareConnection).delete(synchronize_session=False)
        session.query(RateLimitBucket).delete(synchronize_session=False)
        session.commit()


def _seed_accepted_connection() -> tuple[str, dict[str, str], dict[str, str]]:
    patient_id = str(uuid4())
    doctor_id = str(uuid4())
    connection_id = str(uuid4())
    with SessionLocal() as session:
        session.add(
            User(
                id=patient_id,
                email=f"p-{patient_id}@example.test",
                full_name="Audio Patient",
                role="patient",
                password_hash="test-only-hash",
            )
        )
        session.add(
            User(
                id=doctor_id,
                email=f"d-{doctor_id}@example.test",
                full_name="Audio Doctor",
                role="doctor",
                password_hash="test-only-hash",
            )
        )
        session.add(
            CareConnection(
                id=connection_id,
                patient_id=patient_id,
                doctor_id=doctor_id,
                status="accepted",
            )
        )
        session.commit()
    return (
        connection_id,
        {"Authorization": f"Bearer {create_access_token(patient_id)}"},
        {"Authorization": f"Bearer {create_access_token(doctor_id)}"},
    )


def test_send_and_stream_audio_message() -> None:
    connection_id, patient_headers, doctor_headers = _seed_accepted_connection()
    sample_audio = b"ID3\x03\x00\x00\x00\x00\x00\x00sample-mp3-frame"

    upload_res = client.post(
        f"/api/v1/connections/{connection_id}/audio-messages",
        headers=patient_headers,
        data={"duration_seconds": "12"},
        files={"file": ("voice.mp3", sample_audio, "audio/mpeg")},
    )
    assert upload_res.status_code == 201, upload_res.text
    msg = upload_res.json()
    assert msg["is_audio_message"] is True
    assert msg["audio_duration_seconds"] == 12
    assert msg["body"] == "Voice message (0:12)"
    assert "__AUDIO_MSG__" not in msg["body"]

    list_res = client.get(
        f"/api/v1/connections/{connection_id}/messages",
        headers=doctor_headers,
    )
    assert list_res.status_code == 200
    assert any(m["id"] == msg["id"] and m["is_audio_message"] for m in list_res.json())

    stream_res = client.get(
        f"/api/v1/connections/{connection_id}/audio-messages/{msg['id']}",
        headers=doctor_headers,
    )
    assert stream_res.status_code == 200
    assert stream_res.content == sample_audio
    assert stream_res.headers["content-type"].startswith("audio/mpeg")


def test_audio_message_rejects_unsupported_mime_type() -> None:
    connection_id, patient_headers, _ = _seed_accepted_connection()
    res = client.post(
        f"/api/v1/connections/{connection_id}/audio-messages",
        headers=patient_headers,
        files={"file": ("bad.bin", b"1234", "application/octet-stream")},
    )
    assert res.status_code == 422
