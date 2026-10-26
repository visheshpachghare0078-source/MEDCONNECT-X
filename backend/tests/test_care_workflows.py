from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
from uuid import uuid4

from sqlalchemy.dialects import postgresql
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.core.config import settings
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.appointment import Appointment
from app.models.audit_event import AuditEvent
from app.models.care_connection import CareConnection
from app.models.chat_message import ChatMessage
from app.models.doctor_verification import DoctorVerification
from app.models.medical_record import MedicalRecord
from app.models.prescription import Prescription
from app.models.rate_limit_bucket import RateLimitBucket
from app.models.user import User
from app.repositories.doctor_verification_repository import DoctorVerificationRepository
from app.services.notification_service import NotificationService
from app.services.appointment_service import AppointmentService


client = TestClient(app)


def setup_function() -> None:
    init_db()
    with SessionLocal() as session:
        session.query(Appointment).delete(synchronize_session=False)
        session.query(ChatMessage).delete(synchronize_session=False)
        session.query(MedicalRecord).delete(synchronize_session=False)
        session.query(Prescription).delete(synchronize_session=False)
        session.query(CareConnection).delete(synchronize_session=False)
        session.query(DoctorVerification).delete(synchronize_session=False)
        session.query(AuditEvent).delete(synchronize_session=False)
        session.query(RateLimitBucket).delete(synchronize_session=False)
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
                password_hash="test-only-password-hash",
            )
        )
        session.commit()
    return user_id, {"Authorization": f"Bearer {create_access_token(user_id)}"}


def _verify_doctor(doctor_id: str) -> None:
    with SessionLocal() as session:
        session.add(
            DoctorVerification(
                id=str(uuid4()),
                doctor_id=doctor_id,
                specialty="Family Medicine",
                license_number="TEST-LICENSE",
                issuing_region="Test Region",
                status="approved",
            )
        )
        session.commit()


def _connect(patient_headers: dict[str, str], doctor_id: str, doctor_headers: dict[str, str]) -> str:
    requested = client.post(
        "/api/v1/connections/requests",
        headers=patient_headers,
        json={"doctor_id": doctor_id},
    )
    assert requested.status_code == 201
    request_id = requested.json()["id"]
    accepted = client.patch(
        f"/api/v1/connections/requests/{request_id}",
        headers=doctor_headers,
        json={"decision": "accepted"},
    )
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "accepted"
    return request_id


def test_doctor_schedule_lock_compiles_to_postgresql_for_update() -> None:
    session = Mock()

    AppointmentService._lock_doctor_schedule(session, "doctor-1")

    statement = session.execute.call_args.args[0]
    assert "FOR UPDATE" in str(statement.compile(dialect=postgresql.dialect()))


def test_doctor_verification_repository_supports_review_row_lock() -> None:
    session = Mock()
    base_query = session.query.return_value
    locked_query = base_query.populate_existing.return_value.with_for_update.return_value
    locked_query.filter.return_value.first.return_value = None

    DoctorVerificationRepository(session).get_by_id("synthetic-request", for_update=True)

    base_query.populate_existing.assert_called_once_with()
    base_query.populate_existing.return_value.with_for_update.assert_called_once_with()


def test_connection_and_appointment_lifecycle_enforces_doctor_conflicts(monkeypatch) -> None:
    monkeypatch.setattr(NotificationService, "send_to_user", lambda *args, **kwargs: None)
    doctor_id, doctor_headers = _create_user("doctor")
    first_patient_id, first_patient_headers = _create_user("patient")
    second_patient_id, second_patient_headers = _create_user("patient")
    _verify_doctor(doctor_id)

    first_connection = _connect(first_patient_headers, doctor_id, doctor_headers)
    second_connection = _connect(second_patient_headers, doctor_id, doctor_headers)

    created_record = client.post(
        "/api/v1/medical-records",
        headers=first_patient_headers,
        json={
            "title": "Visit summary",
            "category": "visit_summary",
            "recorded_on": datetime.now(timezone.utc).date().isoformat(),
            "notes": "Synthetic test record",
        },
    )
    assert created_record.status_code == 201
    visible_record = client.get(
        f"/api/v1/connections/{first_connection}/medical-records",
        headers=doctor_headers,
    )
    assert visible_record.status_code == 200
    assert [item["id"] for item in visible_record.json()] == [created_record.json()["id"]]

    created_prescription = client.post(
        f"/api/v1/connections/{first_connection}/prescriptions",
        headers=doctor_headers,
        json={
            "medication_name": "Synthetic medication",
            "dosage": "1 tablet",
            "route": "oral",
            "frequency": "once daily",
            "start_date": datetime.now(timezone.utc).date().isoformat(),
        },
    )
    assert created_prescription.status_code == 201
    patient_prescriptions = client.get(
        "/api/v1/prescriptions", headers=first_patient_headers
    )
    assert [item["id"] for item in patient_prescriptions.json()] == [
        created_prescription.json()["id"]
    ]

    sent_message = client.post(
        f"/api/v1/connections/{first_connection}/messages",
        headers=first_patient_headers,
        json={"body": "Synthetic test message"},
    )
    assert sent_message.status_code == 201
    history = client.get(
        f"/api/v1/connections/{first_connection}/messages",
        headers=doctor_headers,
    )
    assert [item["id"] for item in history.json()] == [sent_message.json()["id"]]

    starts_at = datetime.now(timezone.utc) + timedelta(days=2)
    ends_at = starts_at + timedelta(minutes=30)
    first_appointment = client.post(
        "/api/v1/appointments",
        headers=first_patient_headers,
        json={
            "connection_id": first_connection,
            "starts_at": starts_at.isoformat(),
            "ends_at": ends_at.isoformat(),
        },
    )
    assert first_appointment.status_code == 201
    appointment_id = first_appointment.json()["id"]
    assert client.get(
        "/api/v1/appointments", headers=second_patient_headers
    ).json() == []

    wrong_doctor = _create_user("doctor")[1]
    assert client.patch(
        f"/api/v1/appointments/{appointment_id}",
        headers=wrong_doctor,
        json={"decision": "confirmed"},
    ).status_code == 404
    assert client.get(
        f"/api/v1/connections/{first_connection}/medical-records",
        headers=wrong_doctor,
    ).status_code == 404
    assert client.get(
        f"/api/v1/connections/{first_connection}/messages",
        headers=wrong_doctor,
    ).status_code == 404
    assert client.post(
        f"/api/v1/connections/{first_connection}/prescriptions",
        headers=wrong_doctor,
        json={
            "medication_name": "Unauthorized attempt",
            "dosage": "1 tablet",
            "route": "oral",
            "frequency": "once daily",
            "start_date": datetime.now(timezone.utc).date().isoformat(),
        },
    ).status_code == 404

    confirmed = client.patch(
        f"/api/v1/appointments/{appointment_id}",
        headers=doctor_headers,
        json={"decision": "confirmed"},
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"

    overlapping = client.post(
        "/api/v1/appointments",
        headers=second_patient_headers,
        json={
            "connection_id": second_connection,
            "starts_at": starts_at.isoformat(),
            "ends_at": ends_at.isoformat(),
        },
    )
    assert overlapping.status_code == 201
    conflict = client.patch(
        f"/api/v1/appointments/{overlapping.json()['id']}",
        headers=doctor_headers,
        json={"decision": "confirmed"},
    )
    assert conflict.status_code == 409

    cancelled = client.delete(
        f"/api/v1/connections/{first_connection}",
        headers=first_patient_headers,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "revoked"
    patient_appointments = client.get("/api/v1/appointments", headers=first_patient_headers)
    assert patient_appointments.status_code == 200
    assert next(item for item in patient_appointments.json() if item["id"] == appointment_id)["status"] == "cancelled"
    assert first_patient_id != second_patient_id


def test_directory_ranking_switch_uses_substring_fallback(monkeypatch) -> None:
    _, patient_headers = _create_user("patient")
    doctor_ids = []
    for name in ("Alice Brown", "Alexandra Stone"):
        doctor_id, _ = _create_user("doctor")
        doctor_ids.append(doctor_id)
        with SessionLocal() as session:
            session.query(User).filter_by(id=doctor_id).update({User.full_name: name})
            session.commit()
        _verify_doctor(doctor_id)
    monkeypatch.setattr(settings, "doctor_discovery_ranking_enabled", False)

    substring_results = client.get(
        "/api/v1/doctors?query=alice", headers=patient_headers
    )
    fuzzy_only_results = client.get(
        "/api/v1/doctors?query=alce", headers=patient_headers
    )

    assert substring_results.status_code == 200
    assert [doctor["doctor_id"] for doctor in substring_results.json()] == [doctor_ids[0]]
    assert fuzzy_only_results.status_code == 200
    assert fuzzy_only_results.json() == []


def test_directory_ranking_switch_enables_name_ranker(monkeypatch) -> None:
    _, patient_headers = _create_user("patient")
    doctor_id, _ = _create_user("doctor")
    with SessionLocal() as session:
        session.query(User).filter_by(id=doctor_id).update(
            {User.full_name: "Alice Brown"}
        )
        session.commit()
    _verify_doctor(doctor_id)
    monkeypatch.setattr(settings, "doctor_discovery_ranking_enabled", True)

    response = client.get("/api/v1/doctors?query=alce", headers=patient_headers)

    assert response.status_code == 200
    assert [doctor["doctor_id"] for doctor in response.json()] == [doctor_id]


def test_appointment_cursor_requires_timezone_aware_timestamps() -> None:
    _, patient_headers = _create_user("patient")
    response = client.get(
        "/api/v1/appointments",
        headers=patient_headers,
        params={
            "after_starts_at": "2030-01-01T09:00:00",
            "after_created_at": "2030-01-01T08:00:00",
            "after_appointment_id": "cursor-id",
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Appointment cursor timestamps must include a timezone."
