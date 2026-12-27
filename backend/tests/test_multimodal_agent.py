"""Tests for wearable sync, preventive insights, agentic workflow, and audio summary."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.clinical_intelligence import ClinicalAlert, PatientVital
from app.models.rate_limit_bucket import RateLimitBucket
from app.models.user import User

client = TestClient(app)


def setup_function() -> None:
    init_db()
    with SessionLocal() as session:
        session.query(ClinicalAlert).delete(synchronize_session=False)
        session.query(PatientVital).delete(synchronize_session=False)
        session.query(RateLimitBucket).delete(synchronize_session=False)
        session.commit()


def _seed_user(role: str) -> tuple[str, dict[str, str]]:
    user_id = str(uuid4())
    with SessionLocal() as session:
        session.add(
            User(
                id=user_id,
                email=f"{role}-{user_id}@example.test",
                full_name=f"Test {role.title()}",
                role=role,
                password_hash="test-only-password-hash",
            )
        )
        session.commit()
    token = create_access_token(user_id)
    return user_id, {"Authorization": f"Bearer {token}"}


def test_wearable_sync_and_preventive_insights() -> None:
    patient_id, patient_headers = _seed_user("patient")

    sync_res = client.post(
        "/api/v1/patients/vitals/wearable-sync",
        headers=patient_headers,
        json={
            "readings": [
                {"vital_type": "heart_rate", "value": 74.0, "unit": "bpm"},
                {"vital_type": "bp_systolic", "value": 152.0, "unit": "mmHg"},
                {"vital_type": "steps", "value": 3200.0, "unit": "steps"},
            ],
        },
    )
    assert sync_res.status_code == 201, sync_res.text
    assert sync_res.json()["synced_count"] == 3
    assert sync_res.json()["alerts_triggered"] >= 1

    insights_en = client.get(
        f"/api/v1/patients/{patient_id}/preventive-insights",
        headers=patient_headers,
        params={"locale": "en", "age": 52},
    )
    assert insights_en.status_code == 200, insights_en.text
    data = insights_en.json()
    assert data["risk_level"] in ("moderate", "high")
    assert 0.4 <= data["confidence"] <= 1.0
    assert data["doctor_review_required"] is True
    assert len(data["contributing_factors"]) >= 1
    assert len(data["recommendations"]) >= 1
    assert len(data["disease_risk_profiles"]) == 3

    insights_hi = client.get(
        f"/api/v1/patients/{patient_id}/preventive-insights",
        headers=patient_headers,
        params={"locale": "hi"},
    )
    assert insights_hi.status_code == 200
    assert insights_hi.json()["locale"] == "hi"


def test_clinical_workflow_agent_and_audio_summary() -> None:
    _, doctor_headers = _seed_user("doctor")

    agent_res = client.post(
        "/api/v1/ai/workflow-agent",
        headers=doctor_headers,
        json={
            "statement": "I have high fever and chest pain for 2 days and need an appointment",
            "medications": ["Warfarin", "Aspirin"],
            "allergies": ["Penicillin"],
            "recent_vitals": [72.0, 74.0, 73.0, 128.0],
        },
    )
    assert agent_res.status_code == 200, agent_res.text
    agent_data = agent_res.json()
    assert agent_data["requires_doctor_approval"] is True
    assert len(agent_data["explainability_trace"]) == 4
    assert agent_data["confidence"] > 0.5
    assert agent_data["safety"] is not None

    audio_res = client.post(
        "/api/v1/ai/audio-consultation-summary",
        headers=doctor_headers,
        json={
            "transcript": "Patient reports mild headache and fatigue for three days with no fever.",
            "duration_seconds": 320,
        },
    )
    assert audio_res.status_code == 200, audio_res.text
    audio_data = audio_res.json()
    assert audio_data["requires_doctor_approval"] is True
    assert "subjective" in audio_data["soap_draft"]
    assert "plan" in audio_data["soap_draft"]


def test_analyze_medical_report_endpoint() -> None:
    _, doctor_headers = _seed_user("doctor")

    res = client.post(
        "/api/v1/ai/analyze-medical-report",
        headers=doctor_headers,
        json={
            "title": "Annual Metabolic Panel",
            "category": "lab_result",
            "raw_text": "Hemoglobin: 11.2 g/dL, Fasting Blood Glucose: 142 mg/dL, HbA1c: 7.1%, mild fatigue.",
            "locale": "en",
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["requires_doctor_approval"] is True
    assert len(data["biomarkers"]) == 3
    assert len(data["abnormal_findings"]) == 3
    assert data["confidence"] >= 0.8
    assert "out-of-range" in data["plain_language_summary"].lower()
    assert len(data["top_findings"]) == 3
    assert data["top_findings"][0]["status_badge"] in ("🔴 HIGH", "🔴 LOW")
    assert len(data["doctor_discussion_points"]) >= 1

    # Verify Marathi + explicit critical marker behavior
    mr_res = client.post(
        "/api/v1/ai/analyze-medical-report",
        headers=doctor_headers,
        json={
            "title": "Lab Check",
            "category": "lab_result",
            "raw_text": "Hemoglobin: 6.1 g/dL (critical)",
            "locale": "mr",
        },
    )
    assert mr_res.status_code == 200, mr_res.text
    mr_data = mr_res.json()
    assert mr_data["locale"] == "mr"
    assert mr_data["top_findings"][0]["status"] == "critical"
    assert "CRITICAL" in mr_data["top_findings"][0]["status_badge"]
