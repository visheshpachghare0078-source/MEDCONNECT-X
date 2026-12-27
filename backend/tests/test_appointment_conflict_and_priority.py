"""Tests for booking conflict rejection and doctor priority sorting."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.care_connection import CareConnection
from app.models.clinical_intelligence import ClinicalAlert, PatientVital
from app.models.doctor_verification import DoctorVerification
from app.models.user import User

client = TestClient(app)


def _seed_user(role: str, full_name: str) -> tuple[str, dict[str, str]]:
    user_id = str(uuid4())
    with SessionLocal() as session:
        session.add(
            User(
                id=user_id,
                email=f"{role}-{user_id[:8]}@example.test",
                password_hash="not-a-real-hash",
                full_name=full_name,
                role=role,
            )
        )
        if role == "doctor":
            session.add(
                DoctorVerification(
                    id=str(uuid4()),
                    doctor_id=user_id,
                    license_number=f"LIC-{user_id[:8]}",
                    issuing_region="IN-MH",
                    specialty="Cardiology",
                    status="approved",
                )
            )
        session.commit()
    token = create_access_token(user_id)
    return user_id, {"Authorization": f"Bearer {token}"}


def _seed_connection(patient_id: str, doctor_id: str) -> str:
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


def test_booking_conflict_returns_doctor_busy() -> None:
    init_db()
    doctor_id, doctor_headers = _seed_user("doctor", "Dr. Busy")
    p1_id, p1_headers = _seed_user("patient", "Patient One")
    p2_id, p2_headers = _seed_user("patient", "Patient Two")
    conn1 = _seed_connection(p1_id, doctor_id)
    conn2 = _seed_connection(p2_id, doctor_id)

    starts_at = (datetime.now(timezone.utc) + timedelta(days=2)).replace(
        minute=0, second=0, microsecond=0
    )
    ends_at = starts_at + timedelta(hours=1)

    create1 = client.post(
        "/api/v1/appointments",
        headers=p1_headers,
        json={
            "connection_id": conn1,
            "starts_at": starts_at.isoformat(),
            "ends_at": ends_at.isoformat(),
        },
    )
    assert create1.status_code == 201, create1.text
    appt1_id = create1.json()["id"]

    confirm1 = client.patch(
        f"/api/v1/appointments/{appt1_id}",
        headers=doctor_headers,
        json={"decision": "confirmed"},
    )
    assert confirm1.status_code == 200, confirm1.text

    # Second patient tries to book the exact same confirmed time window.
    create2 = client.post(
        "/api/v1/appointments",
        headers=p2_headers,
        json={
            "connection_id": conn2,
            "starts_at": starts_at.isoformat(),
            "ends_at": ends_at.isoformat(),
        },
    )
    assert create2.status_code == 409, create2.text
    assert "doctor is busy" in create2.json()["detail"].lower()


def test_doctor_appointments_sorted_by_patient_priority() -> None:
    init_db()
    doctor_id, doctor_headers = _seed_user("doctor", "Dr. Triage")
    normal_id, normal_headers = _seed_user("patient", "Normal Patient")
    high_id, high_headers = _seed_user("patient", "High Patient")
    urgent_id, urgent_headers = _seed_user("patient", "Urgent Patient")

    conn_normal = _seed_connection(normal_id, doctor_id)
    conn_high = _seed_connection(high_id, doctor_id)
    conn_urgent = _seed_connection(urgent_id, doctor_id)

    base = (datetime.now(timezone.utc) + timedelta(days=3)).replace(
        minute=0, second=0, microsecond=0
    )

    # Book Normal earliest, High middle, Urgent latest.
    for headers, conn, offset_hours in (
        (normal_headers, conn_normal, 0),
        (high_headers, conn_high, 2),
        (urgent_headers, conn_urgent, 4),
    ):
        res = client.post(
            "/api/v1/appointments",
            headers=headers,
            json={
                "connection_id": conn,
                "starts_at": (base + timedelta(hours=offset_hours)).isoformat(),
                "ends_at": (base + timedelta(hours=offset_hours + 1)).isoformat(),
            },
        )
        assert res.status_code == 201, res.text

    with SessionLocal() as session:
        session.add(
            PatientVital(
                id=str(uuid4()),
                patient_id=high_id,
                vital_type="heart_rate",
                value=122.0,
                unit="bpm",
                recorded_at=datetime.now(timezone.utc),
                is_abnormal=True,
            )
        )
        session.add(
            ClinicalAlert(
                id=str(uuid4()),
                patient_id=urgent_id,
                alert_type="vital_range",
                severity="urgent",
                title="Critical SpO2",
                description="SpO2 dropped below threshold.",
                created_at=datetime.now(timezone.utc),
            )
        )
        session.commit()

    listed = client.get("/api/v1/appointments", headers=doctor_headers)
    assert listed.status_code == 200, listed.text
    items = listed.json()
    assert [item["patient_name"] for item in items] == [
        "Urgent Patient",
        "High Patient",
        "Normal Patient",
    ]
    assert items[0]["priority_level"] == "urgent"
    assert "Critical SpO2" in (items[0]["priority_reason"] or "")
    assert items[1]["priority_level"] == "high"
    assert "1 recent abnormal vital" in (items[1]["priority_reason"] or "")
    assert items[2]["priority_level"] == "normal"


def test_appointment_reason_contributes_to_doctor_priority() -> None:
    init_db()
    doctor_id, doctor_headers = _seed_user("doctor", "Dr. Reason")
    routine_id, routine_headers = _seed_user("patient", "Routine Patient")
    fever_id, fever_headers = _seed_user("patient", "Fever Patient")
    chest_id, chest_headers = _seed_user("patient", "Chest Pain Patient")

    conn_routine = _seed_connection(routine_id, doctor_id)
    conn_fever = _seed_connection(fever_id, doctor_id)
    conn_chest = _seed_connection(chest_id, doctor_id)

    base = (datetime.now(timezone.utc) + timedelta(days=4)).replace(
        minute=0, second=0, microsecond=0
    )

    for headers, conn, offset_hours, reason in (
        (routine_headers, conn_routine, 0, "Annual routine checkup"),
        (fever_headers, conn_fever, 2, "Persistent fever since yesterday"),
        (chest_headers, conn_chest, 4, "Mild chest pain while walking"),
    ):
        res = client.post(
            "/api/v1/appointments",
            headers=headers,
            json={
                "connection_id": conn,
                "starts_at": (base + timedelta(hours=offset_hours)).isoformat(),
                "ends_at": (base + timedelta(hours=offset_hours + 1)).isoformat(),
                "reason": reason,
            },
        )
        assert res.status_code == 201, res.text
        assert res.json()["reason"] == reason

    listed = client.get("/api/v1/appointments", headers=doctor_headers)
    assert listed.status_code == 200, listed.text
    items = listed.json()
    assert [item["patient_name"] for item in items] == [
        "Chest Pain Patient",
        "Fever Patient",
        "Routine Patient",
    ]
    assert items[0]["priority_level"] == "urgent"
    assert items[0]["reason"] == "Mild chest pain while walking"
    assert "chest pain" in (items[0]["priority_reason"] or "").lower()
    assert items[1]["priority_level"] == "high"
    assert items[2]["priority_level"] == "normal"
