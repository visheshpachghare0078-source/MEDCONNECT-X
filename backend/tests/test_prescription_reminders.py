"""Tests for daily medication prescription reminders."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.security import create_access_token, hash_password
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.care_connection import CareConnection
from app.models.prescription import Prescription
from app.models.prescription_reminder import PrescriptionReminder
from app.models.user import User

client = TestClient(app)


def setup_function() -> None:
    init_db()
    with SessionLocal() as session:
        session.query(PrescriptionReminder).delete(synchronize_session=False)
        session.query(Prescription).delete(synchronize_session=False)
        session.query(CareConnection).delete(synchronize_session=False)
        session.commit()


def _create_user(role: str, full_name: str) -> tuple[str, dict[str, str]]:
    uid = str(uuid4())
    with SessionLocal() as session:
        session.add(
            User(
                id=uid,
                email=f"{role}-{uid[:6]}@example.com",
                full_name=full_name,
                role=role,
                password_hash=hash_password("TestPass123!"),
                is_active=True,
            )
        )
        session.commit()
    return uid, {"Authorization": f"Bearer {create_access_token(subject=uid)}"}


def test_prescription_schedules_daily_reminders_for_duration_days() -> None:
    doc_id, doc_headers = _create_user("doctor", "Dr. Prescriber")
    pat_id, pat_headers = _create_user("patient", "Patient One")
    conn_id = str(uuid4())
    with SessionLocal() as session:
        session.add(
            CareConnection(
                id=conn_id,
                patient_id=pat_id,
                doctor_id=doc_id,
                status="accepted",
            )
        )
        session.commit()

    start = date(2026, 12, 28)
    create_res = client.post(
        f"/api/v1/connections/{conn_id}/prescriptions",
        headers=doc_headers,
        json={
            "medication_name": "Amoxicillin",
            "dosage": "500 mg",
            "route": "Oral",
            "frequency": "Once daily at night",
            "start_date": start.isoformat(),
            "duration_days": 3,
            "reminder_time": "21:00",
            "reminder_timezone": "Asia/Kolkata",
            "instructions": "Take after dinner",
        },
    )
    assert create_res.status_code == 201
    body = create_res.json()
    assert body["duration_days"] == 3
    assert body["end_date"] == (start + timedelta(days=2)).isoformat()
    assert body["reminder_time"] == "21:00"

    reminders_res = client.get("/api/v1/prescriptions/reminders", headers=pat_headers)
    assert reminders_res.status_code == 200
    reminders = reminders_res.json()
    assert len(reminders) == 3
    assert [r["reminder_date"] for r in reminders] == [
        "2026-12-28",
        "2026-12-29",
        "2026-12-30",
    ]
    # 21:00 IST == 15:30 UTC
    first_dt = datetime.fromisoformat(reminders[0]["scheduled_for"].replace("Z", "+00:00"))
    assert first_dt.astimezone(timezone.utc).hour == 15
    assert first_dt.astimezone(timezone.utc).minute == 30
