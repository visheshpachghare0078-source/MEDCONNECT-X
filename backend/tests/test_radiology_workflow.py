"""End-to-end tests for radiology technician, X-ray screening, verification, lab explanation, and urgency triage."""

from __future__ import annotations

from io import BytesIO
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image

from app.ai.multimodal_agent import MedicalReportAnalyzer
from app.ai.radiology_screening import UNAVAILABLE_MESSAGE
from app.core.security import create_access_token, hash_password
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.care_connection import CareConnection
from app.models.doctor_verification import DoctorVerification
from app.models.radiology import (
    DoctorTechnicianConnection,
    RadiologyCaseAuthorization,
    RadiologyReport,
    RadiologySubmission,
    TechnicianProfile,
)
from app.models.user import User
from app.services.medical_document_scanner import MedicalDocumentScanner
from app.services.medical_document_storage import MedicalDocumentStorage

client = TestClient(app)


def _png_bytes(color: tuple[int, int, int] = (120, 120, 120)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (64, 64), color=color).save(buf, format="PNG")
    return buf.getvalue()


def setup_function() -> None:
    init_db()
    with SessionLocal() as session:
        dialect_name = session.get_bind().dialect.name
        if dialect_name != "sqlite":
            raise RuntimeError(
                f"Refusing to wipe tables in test_radiology_workflow on non-sqlite database "
                f"(dialect={dialect_name!r}). Set DATABASE_URL to a local sqlite test database."
            )
        session.query(RadiologyReport).delete(synchronize_session=False)
        session.query(RadiologySubmission).delete(synchronize_session=False)
        session.query(RadiologyCaseAuthorization).delete(synchronize_session=False)
        session.query(DoctorTechnicianConnection).delete(synchronize_session=False)
        session.query(TechnicianProfile).delete(synchronize_session=False)
        session.query(CareConnection).delete(synchronize_session=False)
        session.query(DoctorVerification).delete(synchronize_session=False)
        session.commit()


def _create_user(*, role: str, full_name: str, approved_doctor: bool = False) -> tuple[str, dict[str, str]]:
    user_id = str(uuid4())
    with SessionLocal() as session:
        user = User(
            id=user_id,
            email=f"{role}-{user_id[:8]}@example.com",
            full_name=full_name,
            role=role,
            password_hash=hash_password("TestPass123!"),
            mfa_secret_encrypted="test-only-encrypted-secret" if role == "admin" else None,
            is_active=True,
        )
        session.add(user)
        if role == "doctor" and approved_doctor:
            session.add(
                DoctorVerification(
                    id=str(uuid4()),
                    doctor_id=user_id,
                    specialty="Radiology",
                    license_number=f"RAD-{user_id[:6]}",
                    issuing_region="Maharashtra",
                    status="approved",
                )
            )
        session.commit()
    token = create_access_token(subject=user_id)
    return user_id, {"Authorization": f"Bearer {token}"}


def test_full_radiology_workflow_and_rbac(monkeypatch) -> None:
    monkeypatch.setattr(MedicalDocumentScanner, "scan", lambda _content: None)
    monkeypatch.setattr(MedicalDocumentStorage, "upload", lambda **_kwargs: None)
    monkeypatch.setattr(
        MedicalDocumentStorage,
        "create_download_url",
        lambda *, storage_key, expires_in: f"https://signed.example.local/{storage_key}?exp={expires_in}",
    )

    admin_id, admin_headers = _create_user(role="admin", full_name="Admin User")
    doc_id, doc_headers = _create_user(role="doctor", full_name="Dr. Radiologist", approved_doctor=True)
    other_doc_id, other_doc_headers = _create_user(role="doctor", full_name="Dr. Other", approved_doctor=True)
    patient_id, patient_headers = _create_user(role="patient", full_name="Patient One")
    other_patient_id, other_patient_headers = _create_user(role="patient", full_name="Patient Two")

    # Connect patient to doctor
    with SessionLocal() as session:
        session.add(
            CareConnection(
                id=str(uuid4()),
                patient_id=patient_id,
                doctor_id=doc_id,
                status="accepted",
            )
        )
        session.commit()

    # 1. Admin creates and verifies radiology technician
    tech_email = f"tech-{uuid4().hex[:6]}@example.com"
    create_tech = client.post(
        "/api/v1/admin/radiology-technicians",
        headers=admin_headers,
        json={
            "email": tech_email,
            "full_name": "Tech Asha",
            "password": "TechPassword123!",
            "mobile_number": "9876543210",
            "qualification": "B.Sc. Radiography",
            "diagnostic_centre": "City Diagnostics",
        },
    )
    assert create_tech.status_code == 201
    tech_id = create_tech.json()["user_id"]
    assert create_tech.json()["verification_status"] == "pending"

    verify_tech = client.post(
        f"/api/v1/admin/radiology-technicians/{tech_id}/verify",
        headers=admin_headers,
        json={"status": "approved", "reviewer_note": "Certificate verified"},
    )
    assert verify_tech.status_code == 200
    assert verify_tech.json()["verification_status"] == "approved"

    # 2. Technician logs in through existing /login endpoint and receives restricted role
    login_res = client.post(
        "/api/v1/login",
        json={"email": tech_email, "password": "TechPassword123!"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["role"] == "radiology_technician"
    tech_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Technician cannot access doctor-only routes
    assert client.get("/api/v1/radiology/technicians", headers=tech_headers).status_code == 403

    # 3. Technician sends connection request; becomes active only after doctor accepts
    conn_req = client.post(
        "/api/v1/radiology/connections",
        headers=tech_headers,
        json={"doctor_id": doc_id},
    )
    assert conn_req.status_code == 201
    conn_id = conn_req.json()["id"]
    assert conn_req.json()["status"] == "pending"

    # Technician cannot accept their own request
    self_accept = client.post(
        f"/api/v1/radiology/connections/{conn_id}/action",
        headers=tech_headers,
        json={"action": "accept"},
    )
    assert self_accept.status_code == 409

    doc_accept = client.post(
        f"/api/v1/radiology/connections/{conn_id}/action",
        headers=doc_headers,
        json={"action": "accept"},
    )
    assert doc_accept.status_code == 200
    assert doc_accept.json()["status"] == "active"

    # 4. Technician upload fails before case authorization, succeeds after authorization
    xray_bytes = _png_bytes((100, 110, 120))
    unauth_upload = client.post(
        "/api/v1/radiology/submissions",
        headers=tech_headers,
        files={"file": ("chest.png", xray_bytes, "image/png")},
        data={
            "assigned_radiologist_id": doc_id,
            "patient_id": patient_id,
            "scan_date": "2026-12-20",
            "scan_type": "chest_xray",
        },
    )
    assert unauth_upload.status_code == 409

    auth_res = client.post(
        "/api/v1/radiology/case-authorizations",
        headers=doc_headers,
        json={"technician_id": tech_id, "patient_id": patient_id, "scan_type": "chest_xray"},
    )
    assert auth_res.status_code == 201

    tech_upload = client.post(
        "/api/v1/radiology/submissions",
        headers=tech_headers,
        files={"file": ("chest.png", xray_bytes, "image/png")},
        data={
            "assigned_radiologist_id": doc_id,
            "patient_id": patient_id,
            "scan_date": "2026-12-20",
            "scan_type": "chest_xray",
        },
    )
    assert tech_upload.status_code == 201
    tech_sub = tech_upload.json()
    assert tech_sub["upload_source"] == "technician"
    assert tech_sub["upload_source_label"] == "Uploaded by Technician"
    assert tech_sub["ai_screening"]["localization_supported"] is False

    # 5. Patient uploads existing X-ray (same bytes -> triggers duplicate_warning without deleting)
    pat_upload = client.post(
        "/api/v1/radiology/submissions",
        headers=patient_headers,
        files={"file": ("patient_xray.png", xray_bytes, "image/png")},
        data={
            "assigned_radiologist_id": doc_id,
            "scan_date": "2026-12-21",
            "scan_type": "chest_xray",
            "notes": "Outside clinic X-ray",
        },
    )
    assert pat_upload.status_code == 201
    pat_sub = pat_upload.json()
    assert pat_sub["upload_source"] == "patient"
    assert pat_sub["upload_source_label"] == "Uploaded by Patient"
    assert pat_sub["verification_status"] == "awaiting_verification"
    assert pat_sub["duplicate_warning"] is True
    assert pat_sub["report"] is None

    # 6. Unified Radiologist Review Inbox shows both sources with filters
    inbox = client.get("/api/v1/radiology/submissions", headers=doc_headers)
    assert inbox.status_code == 200
    assert len(inbox.json()) == 2

    filtered = client.get("/api/v1/radiology/submissions?upload_source=patient", headers=doc_headers)
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["id"] == pat_sub["id"]

    # 7. RBAC: other doctor & other patient cannot view these submissions
    assert (
        client.get(f"/api/v1/radiology/submissions/{pat_sub['id']}", headers=other_doc_headers).status_code
        == 404
    )
    assert (
        client.get(f"/api/v1/radiology/submissions/{pat_sub['id']}", headers=other_patient_headers).status_code
        == 404
    )

    # 8. Radiologist verifies and submits final report; patient can then read verified report
    report_res = client.post(
        f"/api/v1/radiology/submissions/{pat_sub['id']}/report",
        headers=doc_headers,
        json={
            "confirmed_findings": [],
            "interpretation": "No acute cardiopulmonary abnormality seen.",
            "comments": "Correlate clinically.",
        },
    )
    assert report_res.status_code == 200
    assert report_res.json()["review_status"] == "verified"
    assert report_res.json()["report"]["is_verified"] is True

    patient_view = client.get(f"/api/v1/radiology/submissions/{pat_sub['id']}", headers=patient_headers)
    assert patient_view.status_code == 200
    assert patient_view.json()["report"]["interpretation"] == "No acute cardiopulmonary abnormality seen."
    assert patient_view.json()["image_download_url"].startswith("https://signed.example.local/")

    # 9. Deactivating technician blocks login/access
    deact = client.patch(
        f"/api/v1/admin/radiology-technicians/{tech_id}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert deact.status_code == 200
    assert client.get("/api/v1/radiology/submissions", headers=tech_headers).status_code == 403


def test_ai_failure_fallback_and_future_capabilities(monkeypatch) -> None:
    monkeypatch.setattr(MedicalDocumentScanner, "scan", lambda _content: None)
    monkeypatch.setattr(MedicalDocumentStorage, "upload", lambda **_kwargs: None)
    monkeypatch.setattr("app.ai.radiology_screening._load_densenet_model", lambda: None)

    doc_id, _ = _create_user(role="doctor", full_name="Dr. Rad", approved_doctor=True)
    _, patient_headers = _create_user(role="patient", full_name="Patient AI")

    res = client.post(
        "/api/v1/radiology/submissions",
        headers=patient_headers,
        files={"file": ("cxr.png", _png_bytes((200, 200, 200)), "image/png")},
        data={
            "assigned_radiologist_id": doc_id,
            "scan_date": "2026-12-22",
            "scan_type": "chest_xray",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["ai_status"] == "unavailable"
    assert body["ai_message"] == UNAVAILABLE_MESSAGE

    caps = client.get("/api/v1/radiology/capabilities", headers=patient_headers)
    assert caps.status_code == 200
    by_mod = {c["modality"]: c for c in caps.json()}
    assert by_mod["chest_xray"]["supported"] is True
    assert by_mod["ct"]["supported"] is False
    assert by_mod["mri"]["supported"] is False
    assert by_mod["ecg"]["supported"] is False


def test_lab_report_localized_explanations_and_appointment_urgency() -> None:
    raw_ocr = "Hemoglobin 10.5 g/dL 13.0 - 17.0\nHbA1c 6.8 % < 5.7"
    for lang in ("en", "hi", "mr"):
        out = MedicalReportAnalyzer.analyze(
            title="CBC & HbA1c",
            category="lab_result",
            raw_text=raw_ocr,
            attachment_count=1,
            locale=lang,
        )
        assert out["locale"] == lang
        assert len(out["explanations"]) == 2
        assert len(out["doctor_discussion_points"]) >= 1
        assert out["disclaimer"]

    _, patient_headers = _create_user(role="patient", full_name="Patient Triage")
    emerg = client.post(
        "/api/v1/appointments/urgency-assessment",
        headers=patient_headers,
        json={
            "symptoms": ["severe chest pain", "shortness of breath"],
            "severity": "severe",
            "duration_days": 1,
            "worsening": True,
        },
    )
    assert emerg.status_code == 200
    assert emerg.json()["priority_level"] == "emergency"
    assert emerg.json()["emergency_care_recommended"] is True
    assert emerg.json()["uses_ai_xray_scores"] is False


def test_gradcam_overlay_returns_valid_png_for_cnn_model() -> None:
    import torch
    import torch.nn as nn
    from app.ai.radiology_screening import _compute_gradcam_overlay_b64, _prepare_tensor

    torch.manual_seed(42)

    class _TinyChestNet(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.features = nn.Sequential(
                nn.Conv2d(1, 8, kernel_size=3, padding=1),
                nn.ReLU(),
            )
            self.head = nn.Linear(8, 2)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            feat = self.features(x)
            pooled = feat.mean(dim=(2, 3))
            return self.head(pooled)

    model = _TinyChestNet()
    img = Image.new("RGB", (64, 64), color=(60, 60, 60))
    for y in range(20, 44):
        for x in range(20, 44):
            img.putpixel((x, y), (220, 220, 220))
    buf = BytesIO()
    img.save(buf, format="PNG")
    img_bytes = buf.getvalue()
    tensor = _prepare_tensor(img_bytes)
    full_b64, region_b64 = _compute_gradcam_overlay_b64(model, tensor, img_bytes, target_index=0)
    assert full_b64 is not None
    assert len(full_b64) > 50
    assert region_b64 is not None
    assert len(region_b64) > 50
