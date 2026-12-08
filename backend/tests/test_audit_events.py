from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.appointment import Appointment
from app.models.audit_event import AuditEvent
from app.models.care_connection import CareConnection
from app.models.chat_message import ChatMessage
from app.models.device_token import DeviceToken
from app.models.doctor_verification import DoctorVerification
from app.models.medical_record import MedicalRecord
from app.models.prescription import Prescription
from app.models.privacy_request import PrivacyRequest
from app.models.profile import Profile
from app.models.user import User


client = TestClient(app)


def setup_function() -> None:
    init_db()
    with SessionLocal() as session:
        for model in (
            AuditEvent,
            Prescription,
            MedicalRecord,
            ChatMessage,
            Appointment,
            DeviceToken,
            PrivacyRequest,
            CareConnection,
            DoctorVerification,
            Profile,
            User,
        ):
            session.query(model).delete(synchronize_session=False)
        session.commit()


def _create_user(role: str) -> tuple[str, dict[str, str]]:
    user_id = str(uuid4())
    with SessionLocal() as session:
        session.add(
            User(
                id=user_id,
                email=f"{user_id}@example.test",
                full_name=f"Test {role.title()}",
                role=role,
                password_hash="unused-test-password-hash",
                mfa_secret_encrypted="test-only-encrypted-secret" if role == "admin" else None,
            )
        )
        session.commit()
    return user_id, {"Authorization": f"Bearer {create_access_token(user_id)}"}


def _create_connection(patient_id: str, doctor_id: str) -> str:
    connection_id = str(uuid4())
    with SessionLocal() as session:
        session.add(
            CareConnection(
                id=connection_id,
                patient_id=patient_id,
                doctor_id=doctor_id,
                status="accepted",
            )
        )
        session.commit()
    return connection_id


def _admin_events(admin_headers: dict[str, str], **params: str) -> list[dict[str, object]]:
    response = client.get(
        "/api/v1/admin/audit-events", headers=admin_headers, params=params
    )
    assert response.status_code == 200
    return response.json()


def test_medical_record_creation_and_reads_are_audited_without_content() -> None:
    patient_id, patient_headers = _create_user("patient")
    sensitive_note = "Confidential test note 8c5f"
    created = client.post(
        "/api/v1/medical-records",
        headers=patient_headers,
        json={
            "title": "Sensitive test title",
            "category": "visit_summary",
            "recorded_on": "2026-10-20",
            "notes": sensitive_note,
        },
    )
    assert created.status_code == 201
    record_id = created.json()["id"]

    listed = client.get("/api/v1/medical-records", headers=patient_headers)
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == record_id

    forbidden = client.get("/api/v1/admin/audit-events", headers=patient_headers)
    assert forbidden.status_code == 403

    admin_id, admin_headers = _create_user("admin")
    events = _admin_events(
        admin_headers,
        actor_user_id=patient_id,
    )
    assert {event["action"] for event in events} == {
        "medical_record.created",
        "medical_record.collection_read",
    }
    created_event = next(event for event in events if event["action"] == "medical_record.created")
    assert created_event["resource_id"] == record_id
    assert all(event["actor_user_id"] == patient_id for event in events)
    event_text = str(events)
    assert sensitive_note not in event_text
    assert "Sensitive test title" not in event_text
    assert admin_id not in {event["actor_user_id"] for event in events}


def test_prescription_creation_and_collection_reads_are_audited() -> None:
    patient_id, patient_headers = _create_user("patient")
    doctor_id, doctor_headers = _create_user("doctor")
    connection_id = _create_connection(patient_id, doctor_id)
    private_medication = "Test-only-medication 45db"

    created = client.post(
        f"/api/v1/connections/{connection_id}/prescriptions",
        headers=doctor_headers,
        json={
            "medication_name": private_medication,
            "dosage": "1 tablet",
            "route": "oral",
            "frequency": "once daily",
            "start_date": "2026-10-20",
            "instructions": "Private test instruction",
        },
    )
    assert created.status_code == 201

    patient_list = client.get("/api/v1/prescriptions", headers=patient_headers)
    doctor_list = client.get(
        f"/api/v1/connections/{connection_id}/prescriptions",
        headers=doctor_headers,
    )
    assert patient_list.status_code == 200
    assert doctor_list.status_code == 200

    _, admin_headers = _create_user("admin")
    created_events = _admin_events(
        admin_headers,
        action="prescription.created",
    )
    patient_reads = _admin_events(
        admin_headers,
        actor_user_id=patient_id,
        resource_type="prescription_collection",
    )
    doctor_reads = _admin_events(
        admin_headers,
        actor_user_id=doctor_id,
        resource_type="prescription_collection",
    )
    assert len(created_events) == 1
    assert len(patient_reads) == 1
    assert len(doctor_reads) == 1
    assert created_events[0]["resource_id"] == created.json()["id"]
    assert private_medication not in str(created_events + patient_reads + doctor_reads)
    assert "Private test instruction" not in str(created_events + patient_reads + doctor_reads)


def test_doctor_verification_submission_reads_and_review_are_audited(monkeypatch) -> None:
    from app.core.config import settings
    from app.services.medical_document_scanner import MedicalDocumentScanner
    from app.services.medical_document_storage import MedicalDocumentStorage

    monkeypatch.setattr(settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(settings, "supabase_service_role_key", "test-service-role-key")
    monkeypatch.setattr(MedicalDocumentScanner, "scan", staticmethod(lambda content: None))
    monkeypatch.setattr(MedicalDocumentStorage, "upload", staticmethod(lambda **kwargs: None))

    doctor_id, doctor_headers = _create_user("doctor")
    license_number = "PRIVATE-LICENSE-7a92"
    submitted = client.post(
        "/api/v1/doctor-verifications",
        headers=doctor_headers,
        json={
            "specialty": "Cardiology",
            "license_number": license_number,
            "issuing_region": "Test Region",
        },
    )
    assert submitted.status_code == 201
    request_id = submitted.json()["id"]

    attached = client.post(
        "/api/v1/doctor-verifications/me/document",
        headers=doctor_headers,
        files={"file": ("license.pdf", b"%PDF-1.4\n%audit-license\n", "application/pdf")},
    )
    assert attached.status_code == 200

    fetched = client.get("/api/v1/doctor-verifications/me", headers=doctor_headers)
    assert fetched.status_code == 200

    _, admin_headers = _create_user("admin")
    queue = client.get("/api/v1/admin/doctor-verifications", headers=admin_headers)
    assert queue.status_code == 200
    reviewed = client.patch(
        f"/api/v1/admin/doctor-verifications/{request_id}",
        headers=admin_headers,
        json={"decision": "approved", "note": "Private review note"},
    )
    assert reviewed.status_code == 200

    events = _admin_events(admin_headers)
    actions = {event["action"] for event in events}
    assert {
        "doctor_verification.submitted",
        "doctor_verification.viewed",
        "doctor_verification.queue_read",
        "doctor_verification.approved",
    }.issubset(actions)
    assert all(
        event["resource_id"] != license_number
        for event in events
    )
    assert license_number not in str(events)
    assert "Private review note" not in str(events)


def test_chat_message_send_is_audited_without_message_body() -> None:
    patient_id, patient_headers = _create_user("patient")
    doctor_id, _ = _create_user("doctor")
    connection_id = _create_connection(patient_id, doctor_id)
    private_body = "Private test message 3e61"

    sent = client.post(
        f"/api/v1/connections/{connection_id}/messages",
        headers=patient_headers,
        json={"body": private_body},
    )
    assert sent.status_code == 201

    _, admin_headers = _create_user("admin")
    events = _admin_events(admin_headers, action="chat.message_sent")
    assert len(events) == 1
    assert events[0]["actor_user_id"] == patient_id
    assert events[0]["resource_id"] == sent.json()["id"]
    assert private_body not in str(events)


def test_connection_and_appointment_lifecycle_are_audited_without_schedule_details() -> None:
    patient_id, patient_headers = _create_user("patient")
    doctor_id, doctor_headers = _create_user("doctor")
    _, admin_headers = _create_user("admin")
    with SessionLocal() as session:
        session.add(
            DoctorVerification(
                id=str(uuid4()),
                doctor_id=doctor_id,
                specialty="Test specialty",
                license_number="TEST-LICENSE-AUDIT",
                issuing_region="Test region",
                status="approved",
            )
        )
        session.commit()

    requested = client.post(
        "/api/v1/connections/requests",
        headers=patient_headers,
        json={"doctor_id": doctor_id},
    )
    assert requested.status_code == 201
    connection_id = requested.json()["id"]

    incoming = client.get(
        "/api/v1/connections/requests/incoming",
        headers=doctor_headers,
    )
    outgoing = client.get(
        "/api/v1/connections/requests/outgoing",
        headers=patient_headers,
    )
    assert incoming.status_code == 200
    assert outgoing.status_code == 200

    accepted = client.patch(
        f"/api/v1/connections/requests/{connection_id}",
        headers=doctor_headers,
        json={"decision": "accepted"},
    )
    assert accepted.status_code == 200
    listed_connections = client.get("/api/v1/connections", headers=patient_headers)
    assert listed_connections.status_code == 200

    starts_at = datetime.now(timezone.utc) + timedelta(days=2)
    ends_at = starts_at + timedelta(minutes=30)
    created_appointment = client.post(
        "/api/v1/appointments",
        headers=patient_headers,
        json={
            "connection_id": connection_id,
            "starts_at": starts_at.isoformat(),
            "ends_at": ends_at.isoformat(),
        },
    )
    assert created_appointment.status_code == 201
    appointment_id = created_appointment.json()["id"]

    confirmed = client.patch(
        f"/api/v1/appointments/{appointment_id}",
        headers=doctor_headers,
        json={"decision": "confirmed"},
    )
    assert confirmed.status_code == 200

    second_starts_at = starts_at + timedelta(days=1)
    second_ends_at = second_starts_at + timedelta(minutes=30)
    second_appointment = client.post(
        "/api/v1/appointments",
        headers=patient_headers,
        json={
            "connection_id": connection_id,
            "starts_at": second_starts_at.isoformat(),
            "ends_at": second_ends_at.isoformat(),
        },
    )
    assert second_appointment.status_code == 201
    second_appointment_id = second_appointment.json()["id"]

    listed_appointments = client.get("/api/v1/appointments", headers=patient_headers)
    assert listed_appointments.status_code == 200
    cancelled = client.delete(
        f"/api/v1/appointments/{second_appointment_id}",
        headers=patient_headers,
    )
    assert cancelled.status_code == 200
    revoked = client.delete(
        f"/api/v1/connections/{connection_id}",
        headers=patient_headers,
    )
    assert revoked.status_code == 200

    events = _admin_events(admin_headers)
    actions = {event["action"] for event in events}
    assert {
        "care_connection.requested",
        "care_connection.queue_read",
        "care_connection.requests_read",
        "care_connection.accepted",
        "care_connection.collection_read",
        "care_connection.revoked",
        "appointment.created",
        "appointment.confirmed",
        "appointment.collection_read",
        "appointment.cancelled",
    }.issubset(actions)
    appointment_events = [
        event for event in events if event["resource_type"] == "appointment"
    ]
    assert {event["resource_id"] for event in appointment_events} == {
        appointment_id,
        second_appointment_id,
    }
    assert all(starts_at.isoformat() not in str(event) for event in appointment_events)
    assert all(ends_at.isoformat() not in str(event) for event in appointment_events)
    assert all(second_starts_at.isoformat() not in str(event) for event in appointment_events)
    assert all(second_ends_at.isoformat() not in str(event) for event in appointment_events)


def test_admin_audit_time_range_filters_require_valid_timezone_aware_range() -> None:
    admin_id, admin_headers = _create_user("admin")
    boundary = datetime.now(timezone.utc)
    event_ids = {
        "before": str(uuid4()),
        "inside": str(uuid4()),
        "after": str(uuid4()),
    }
    with SessionLocal() as session:
        for label, occurred_at in (
            ("before", boundary - timedelta(days=1)),
            ("inside", boundary),
            ("after", boundary + timedelta(days=1)),
        ):
            session.add(
                AuditEvent(
                    id=event_ids[label],
                    actor_user_id=admin_id,
                    action="audit.range_test",
                    resource_type="test_resource",
                    resource_id=label,
                    occurred_at=occurred_at,
                )
            )
        session.commit()

    filtered = client.get(
        "/api/v1/admin/audit-events",
        headers=admin_headers,
        params={
            "occurred_after": (boundary - timedelta(hours=1)).isoformat(),
            "occurred_before": (boundary + timedelta(hours=1)).isoformat(),
            "action": "audit.range_test",
        },
    )
    assert filtered.status_code == 200
    assert [event["id"] for event in filtered.json()] == [event_ids["inside"]]

    naive_range = client.get(
        "/api/v1/admin/audit-events",
        headers=admin_headers,
        params={"occurred_after": "2026-01-01T00:00:00"},
    )
    reversed_range = client.get(
        "/api/v1/admin/audit-events",
        headers=admin_headers,
        params={
            "occurred_after": (boundary + timedelta(hours=1)).isoformat(),
            "occurred_before": (boundary - timedelta(hours=1)).isoformat(),
        },
    )
    assert naive_range.status_code == 422
    assert reversed_range.status_code == 422


def test_admin_audit_events_support_stable_cursor_pagination() -> None:
    admin_id, admin_headers = _create_user("admin")
    occurred_at = datetime.now(timezone.utc)
    event_ids = ["cursor-a", "cursor-b", "cursor-c"]
    with SessionLocal() as session:
        for event_id in event_ids:
            session.add(
                AuditEvent(
                    id=event_id,
                    actor_user_id=admin_id,
                    action="audit.cursor_test",
                    resource_type="test_resource",
                    resource_id=event_id,
                    occurred_at=occurred_at,
                )
            )
        session.commit()

    first_page = _admin_events(
        admin_headers,
        action="audit.cursor_test",
        limit="2",
    )
    assert [event["id"] for event in first_page] == ["cursor-c", "cursor-b"]
    assert first_page[0]["occurred_at"].endswith("Z")

    second_page = _admin_events(
        admin_headers,
        action="audit.cursor_test",
        limit="2",
        before_occurred_at=first_page[-1]["occurred_at"],
        before_event_id=first_page[-1]["id"],
    )
    assert [event["id"] for event in second_page] == ["cursor-a"]

    incomplete_cursor = client.get(
        "/api/v1/admin/audit-events",
        headers=admin_headers,
        params={"before_event_id": "cursor-b"},
    )
    assert incomplete_cursor.status_code == 422
