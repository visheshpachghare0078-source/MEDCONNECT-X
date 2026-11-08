from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import create_access_token
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.appointment import Appointment
from app.models.appointment_reminder import AppointmentReminder
from app.models.audit_event import AuditEvent
from app.models.care_connection import CareConnection
from app.models.chat_message import ChatMessage
from app.models.device_token import DeviceToken
from app.models.doctor_availability import DoctorAvailability
from app.models.doctor_verification import DoctorVerification
from app.models.medical_record import MedicalRecord
from app.models.medical_record_document import MedicalRecordDocument
from app.models.notification_delivery import NotificationDelivery
from app.models.rate_limit_bucket import RateLimitBucket
from app.models.user import User
from app.models.user_preference import UserPreference
from app.services.notification_service import NotificationService


client = TestClient(app)


def setup_function() -> None:
    init_db()
    with SessionLocal() as session:
        session.query(ChatMessage).delete(synchronize_session=False)
        session.query(AppointmentReminder).delete(synchronize_session=False)
        session.query(Appointment).delete(synchronize_session=False)
        session.query(MedicalRecordDocument).delete(synchronize_session=False)
        session.query(MedicalRecord).delete(synchronize_session=False)
        session.query(DoctorAvailability).delete(synchronize_session=False)
        session.query(CareConnection).delete(synchronize_session=False)
        session.query(DoctorVerification).delete(synchronize_session=False)
        session.query(UserPreference).delete(synchronize_session=False)
        session.query(NotificationDelivery).delete(synchronize_session=False)
        session.query(DeviceToken).delete(synchronize_session=False)
        session.query(AuditEvent).delete(synchronize_session=False)
        session.query(RateLimitBucket).delete(synchronize_session=False)
        session.commit()


def _user(role: str, name: str | None = None) -> tuple[str, dict[str, str]]:
    user_id = str(uuid4())
    with SessionLocal() as session:
        session.add(User(
            id=user_id,
            email=f"{user_id}@example.test",
            full_name=name or f"Feature {role.title()}",
            role=role,
            password_hash="test-only-password-hash",
            mfa_secret_encrypted="test-only-encrypted-secret" if role == "admin" else None,
        ))
        session.commit()
    return user_id, {"Authorization": f"Bearer {create_access_token(user_id)}"}


def _active_connection(patient_id: str, doctor_id: str) -> str:
    connection_id = str(uuid4())
    with SessionLocal() as session:
        session.add(CareConnection(
            id=connection_id, patient_id=patient_id, doctor_id=doctor_id,
            status="accepted", requested_at=datetime.now(timezone.utc),
        ))
        session.add(DoctorVerification(
            id=str(uuid4()), doctor_id=doctor_id, specialty="Family Medicine",
            license_number="TEST-LICENSE", issuing_region="Test Region", status="approved",
        ))
        session.commit()
    return connection_id


def test_preferences_are_user_scoped_and_update_accessibility_and_notifications() -> None:
    patient_id, headers = _user("patient")
    _, other_headers = _user("patient")

    defaults = client.get("/api/v1/preferences", headers=headers)
    assert defaults.status_code == 200
    assert defaults.json()["appointment_reminders_enabled"] is True

    updated = client.put("/api/v1/preferences", headers=headers, json={
        "locale": "hi",
        "large_text": True,
        "high_contrast": True,
        "appointment_reminders_enabled": False,
        "message_notifications_enabled": True,
        "push_notifications_enabled": False,
    })
    assert updated.status_code == 200
    assert updated.json()["user_id"] == patient_id
    assert updated.json()["locale"] == "hi"
    assert updated.json()["large_text"] is True
    assert updated.json()["appointment_reminders_enabled"] is False
    assert client.get("/api/v1/preferences", headers=other_headers).json()["locale"] == "en"


def test_rescheduling_requires_other_participant_and_refreshes_reminders(monkeypatch) -> None:
    monkeypatch.setattr(NotificationService, "send_to_user", lambda *args, **kwargs: None)
    patient_id, patient_headers = _user("patient")
    doctor_id, doctor_headers = _user("doctor")
    connection_id = _active_connection(patient_id, doctor_id)
    starts_at = datetime.now(timezone.utc) + timedelta(days=3)
    ends_at = starts_at + timedelta(minutes=45)
    created = client.post("/api/v1/appointments", headers=patient_headers, json={
        "connection_id": connection_id,
        "starts_at": starts_at.isoformat(),
        "ends_at": ends_at.isoformat(),
    })
    assert created.status_code == 201
    appointment_id = created.json()["id"]
    assert client.patch(f"/api/v1/appointments/{appointment_id}", headers=doctor_headers,
                        json={"decision": "confirmed"}).status_code == 200

    proposed_start = starts_at + timedelta(days=1)
    proposal = client.post(f"/api/v1/appointments/{appointment_id}/reschedule", headers=patient_headers, json={
        "starts_at": proposed_start.isoformat(),
        "ends_at": (proposed_start + timedelta(minutes=45)).isoformat(),
    })
    assert proposal.status_code == 200
    assert proposal.json()["reschedule_requested_by_user_id"] == patient_id
    assert client.patch(f"/api/v1/appointments/{appointment_id}/reschedule", headers=patient_headers,
                        json={"decision": "accepted"}).status_code == 409

    accepted = client.patch(f"/api/v1/appointments/{appointment_id}/reschedule", headers=doctor_headers,
                            json={"decision": "accepted"})
    assert accepted.status_code == 200
    assert accepted.json()["starts_at"] == proposed_start.isoformat().replace("+00:00", "Z") or datetime.fromisoformat(accepted.json()["starts_at"]).astimezone(timezone.utc) == proposed_start
    assert accepted.json()["schedule_version"] == 1
    assert accepted.json()["reschedule_requested_by_user_id"] is None
    with SessionLocal() as session:
        reminder_versions = {
            row.schedule_version for row in session.query(AppointmentReminder)
            .filter(AppointmentReminder.appointment_id == appointment_id).all()
        }
    assert reminder_versions == {0, 1}


def test_cancelled_appointment_clears_pending_reschedule(monkeypatch) -> None:
    monkeypatch.setattr(NotificationService, "send_to_user", lambda *args, **kwargs: None)
    patient_id, patient_headers = _user("patient")
    doctor_id, doctor_headers = _user("doctor")
    connection_id = _active_connection(patient_id, doctor_id)
    starts_at = datetime.now(timezone.utc) + timedelta(days=4)
    ends_at = starts_at + timedelta(minutes=30)

    created = client.post("/api/v1/appointments", headers=patient_headers, json={
        "connection_id": connection_id,
        "starts_at": starts_at.isoformat(),
        "ends_at": ends_at.isoformat(),
    })
    assert created.status_code == 201
    appointment_id = created.json()["id"]
    assert client.patch(
        f"/api/v1/appointments/{appointment_id}",
        headers=doctor_headers,
        json={"decision": "confirmed"},
    ).status_code == 200

    proposed_start = starts_at + timedelta(days=1)
    proposal = client.post(
        f"/api/v1/appointments/{appointment_id}/reschedule",
        headers=patient_headers,
        json={
            "starts_at": proposed_start.isoformat(),
            "ends_at": (proposed_start + timedelta(minutes=30)).isoformat(),
        },
    )
    assert proposal.status_code == 200
    assert proposal.json()["reschedule_requested_by_user_id"] == patient_id

    cancelled = client.delete(
        f"/api/v1/appointments/{appointment_id}", headers=patient_headers
    )

    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["proposed_starts_at"] is None
    assert cancelled.json()["proposed_ends_at"] is None
    assert cancelled.json()["reschedule_requested_by_user_id"] is None


def test_weekday_and_local_time_filter_matches_published_hours(monkeypatch) -> None:
    monkeypatch.setattr(settings, "doctor_discovery_ranking_enabled", False)
    _, patient_headers = _user("patient")
    doctor_id, _ = _user("doctor", "Available Doctor")
    with SessionLocal() as session:
        session.add(DoctorVerification(
            id=str(uuid4()), doctor_id=doctor_id, specialty="Family Medicine",
            license_number="TEST-LICENSE", issuing_region="Test Region", status="approved",
        ))
        session.add(DoctorAvailability(
            id=str(uuid4()), doctor_id=doctor_id, weekday=2,
            starts_at="09:00", ends_at="17:00", timezone="UTC",
        ))
        session.commit()

    available = client.get("/api/v1/doctors", headers=patient_headers,
                          params={"available_weekday": 2, "available_at": "16:00"})
    unavailable = client.get("/api/v1/doctors", headers=patient_headers,
                             params={"available_weekday": 2, "available_at": "17:00"})
    assert doctor_id in {item["doctor_id"] for item in available.json()}
    assert doctor_id not in {item["doctor_id"] for item in unavailable.json()}


def test_availability_rejects_unknown_timezone() -> None:
    _, doctor_headers = _user("doctor")
    response = client.put(
        "/api/v1/doctor/availability",
        headers=doctor_headers,
        json={
            "blocks": [
                {
                    "weekday": 0,
                    "starts_at": "09:00",
                    "ends_at": "10:00",
                    "timezone": "Not/A_Real_Zone",
                }
            ]
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"] == (
        "Each availability block must use a valid IANA timezone."
    )


def test_chat_read_receipts_and_private_document_sharing(monkeypatch) -> None:
    monkeypatch.setattr(NotificationService, "send_to_user", lambda *args, **kwargs: None)
    patient_id, patient_headers = _user("patient")
    doctor_id, doctor_headers = _user("doctor")
    connection_id = _active_connection(patient_id, doctor_id)
    record_id = str(uuid4())
    document_id = str(uuid4())
    with SessionLocal() as session:
        session.add(MedicalRecord(
            id=record_id, patient_id=patient_id, created_by_user_id=patient_id,
            title="Synthetic record", category="visit_summary", recorded_on=date.today(),
        ))
        session.add(MedicalRecordDocument(
            id=document_id, medical_record_id=record_id,
            storage_key=f"test-{uuid4().hex}.pdf", content_type="application/pdf",
            size_bytes=256,
        ))
        session.commit()

    sent = client.post(f"/api/v1/connections/{connection_id}/messages", headers=patient_headers,
                       json={"body": "Please review this document."})
    assert sent.status_code == 201
    receipt = client.post(f"/api/v1/connections/{connection_id}/messages/read", headers=doctor_headers)
    assert receipt.status_code == 200 and receipt.json()["updated_count"] == 1
    history = client.get(f"/api/v1/connections/{connection_id}/messages", headers=patient_headers)
    assert history.json()[0]["read_at"] is not None

    options = client.get(f"/api/v1/connections/{connection_id}/documents", headers=doctor_headers)
    assert options.status_code == 200
    assert options.json()[0]["document_id"] == document_id
    shared = client.post(f"/api/v1/connections/{connection_id}/messages", headers=patient_headers,
                         json={"attachment_document_id": document_id})
    assert shared.status_code == 201
    assert shared.json()["attachment_medical_record_id"] == record_id
    assert shared.json()["attachment_record_title"] == "Synthetic record"
    assert shared.json()["attachment_size_bytes"] == 256
    assert shared.json()["body"] is None


def test_admin_operations_summary_is_aggregate_and_admin_only() -> None:
    patient_id, patient_headers = _user("patient", "Private Patient Name")
    _, admin_headers = _user("admin")
    response = client.get("/api/v1/admin/operations-summary", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["database"] == "connected"
    assert isinstance(response.json()["appointments"], dict)
    assert patient_id not in response.text
    assert "Private Patient Name" not in response.text
    assert client.get("/api/v1/admin/operations-summary", headers=patient_headers).status_code == 403
