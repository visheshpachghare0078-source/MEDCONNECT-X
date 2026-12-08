"""End-to-end multi-role care lifecycle test across Auth, Verification, Booking, Chat, Clinical AI, and Admin."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import create_access_token
from app.services.medical_document_scanner import MedicalDocumentScanner
from app.services.medical_document_storage import MedicalDocumentStorage
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.appointment import Appointment
from app.models.audit_event import AuditEvent
from app.models.care_connection import CareConnection
from app.models.chat_message import ChatMessage
from app.models.clinical_intelligence import ClinicalAlert, ClinicalSummary, PatientVital
from app.models.doctor_availability import DoctorAvailability
from app.models.doctor_verification import DoctorVerification
from app.models.prescription import Prescription
from app.models.rate_limit_bucket import RateLimitBucket
from app.models.user import User

client = TestClient(app)


def setup_function() -> None:
    init_db()
    with SessionLocal() as session:
        for model in (
            ClinicalAlert,
            ClinicalSummary,
            PatientVital,
            Prescription,
            ChatMessage,
            Appointment,
            DoctorAvailability,
            CareConnection,
            DoctorVerification,
            AuditEvent,
            RateLimitBucket,
        ):
            session.query(model).delete(synchronize_session=False)
        session.commit()


def _register_and_headers(role: str, full_name: str) -> tuple[str, dict[str, str]]:
    email = f"{role}-{uuid4()}@example.test"
    res = client.post(
        "/api/v1/register",
        json={
            "email": email,
            "password": "StrongPassword!2026",
            "full_name": full_name,
            "role": role,
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    return body["user"]["id"], {"Authorization": f"Bearer {body['access_token']}"}


def _seed_admin_headers() -> dict[str, str]:
    admin_id = str(uuid4())
    with SessionLocal() as session:
        session.add(
            User(
                id=admin_id,
                email=f"admin-{admin_id}@example.test",
                full_name="E2E Admin",
                role="admin",
                password_hash="test-only-password-hash",
                mfa_secret_encrypted="test-only-encrypted-secret",
            )
        )
        session.commit()
    token = create_access_token(admin_id)
    return {"Authorization": f"Bearer {token}"}


def test_full_patient_doctor_admin_care_lifecycle(monkeypatch) -> None:
    monkeypatch.setattr(settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(settings, "supabase_service_role_key", "test-service-role-key")
    monkeypatch.setattr(MedicalDocumentScanner, "scan", staticmethod(lambda content: None))
    monkeypatch.setattr(MedicalDocumentStorage, "upload", staticmethod(lambda **kwargs: None))

    patient_id, patient_headers = _register_and_headers("patient", "E2E Patient")
    doctor_id, doctor_headers = _register_and_headers("doctor", "Dr. E2E Specialist")
    admin_headers = _seed_admin_headers()

    # 1. Doctor submits verification with license document & Admin approves
    ver_res = client.post(
        "/api/v1/doctor-verifications/with-document",
        headers=doctor_headers,
        data={
            "specialty": "Cardiology",
            "license_number": f"LIC-{uuid4().hex[:8].upper()}",
            "issuing_region": "CA",
        },
        files={"file": ("license.pdf", b"%PDF-1.4\n%e2e-license\n", "application/pdf")},
    )
    assert ver_res.status_code == 201, ver_res.text
    verification_id = ver_res.json()["id"]

    review_res = client.patch(
        f"/api/v1/admin/doctor-verifications/{verification_id}",
        headers=admin_headers,
        json={"decision": "approved", "note": "Verified in E2E"},
    )
    assert review_res.status_code == 200, review_res.text
    assert review_res.json()["status"] == "approved"

    # 2. Doctor configures availability for tomorrow
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).date()
    weekday = tomorrow.weekday()
    avail_res = client.put(
        "/api/v1/doctor/availability",
        headers=doctor_headers,
        json={
            "blocks": [
                {
                    "weekday": weekday,
                    "starts_at": "09:00",
                    "ends_at": "12:00",
                    "timezone": "UTC",
                }
            ]
        },
    )
    assert avail_res.status_code == 200, avail_res.text

    # 3. Patient discovers verified doctor and establishes connection
    docs_res = client.get("/api/v1/doctors", headers=patient_headers, params={"specialty": "Cardiology"})
    assert docs_res.status_code == 200, docs_res.text
    assert any(d["doctor_id"] == doctor_id for d in docs_res.json())

    conn_req = client.post(
        "/api/v1/connections/requests",
        headers=patient_headers,
        json={"doctor_id": doctor_id},
    )
    assert conn_req.status_code == 201, conn_req.text
    connection_id = conn_req.json()["id"]

    conn_resp = client.patch(
        f"/api/v1/connections/requests/{connection_id}",
        headers=doctor_headers,
        json={"decision": "accepted"},
    )
    assert conn_resp.status_code == 200, conn_resp.text
    assert conn_resp.json()["status"] == "accepted"

    # 4. Patient fetches available slots and books an appointment
    slots_res = client.get(
        f"/api/v1/doctors/{doctor_id}/availability",
        headers=patient_headers,
        params={
            "from_date": tomorrow.isoformat(),
            "to_date": tomorrow.isoformat(),
            "duration_minutes": 60,
        },
    )
    assert slots_res.status_code == 200, slots_res.text
    slots = slots_res.json()
    assert len(slots) >= 1

    appt_res = client.post(
        "/api/v1/appointments",
        headers=patient_headers,
        json={
            "connection_id": connection_id,
            "starts_at": slots[0]["starts_at"],
            "ends_at": slots[0]["ends_at"],
        },
    )
    assert appt_res.status_code == 201, appt_res.text

    # 5. Real-time chat message exchange
    msg_res = client.post(
        f"/api/v1/connections/{connection_id}/messages",
        headers=patient_headers,
        json={"body": "Hello doctor, sharing my symptoms before our visit."},
    )
    assert msg_res.status_code == 201, msg_res.text

    # 6. Doctor creates a prescription and Patient logs vitals
    rx_res = client.post(
        f"/api/v1/connections/{connection_id}/prescriptions",
        headers=doctor_headers,
        json={
            "medication_name": "Atorvastatin",
            "dosage": "10 mg",
            "route": "oral",
            "frequency": "once daily",
            "start_date": tomorrow.isoformat(),
            "instructions": "Once daily at bedtime",
        },
    )
    assert rx_res.status_code == 201, rx_res.text

    vital_res = client.post(
        "/api/v1/patients/vitals",
        headers=patient_headers,
        json={
            "patient_id": patient_id,
            "vital_type": "heart_rate",
            "value": 78.0,
            "unit": "bpm",
        },
    )
    assert vital_res.status_code == 201, vital_res.text

    timeline_res = client.get(f"/api/v1/patients/{patient_id}/timeline", headers=doctor_headers)
    assert timeline_res.status_code == 200, timeline_res.text
    assert len(timeline_res.json()["timeline"]) >= 1

    # 7. Admin verifies audit events and AI analytics telemetry
    audit_res = client.get("/api/v1/admin/audit-events", headers=admin_headers)
    assert audit_res.status_code == 200, audit_res.text
    assert len(audit_res.json()) >= 1

    analytics_res = client.get("/api/v1/admin/ai-analytics-summary", headers=admin_headers)
    assert analytics_res.status_code == 200, analytics_res.text
    assert analytics_res.json()["total_vitals_logged"] >= 1
