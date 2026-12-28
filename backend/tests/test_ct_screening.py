"""Tests for experimental MONAI CT screening workflow and safety gates."""

from __future__ import annotations

import gzip
import io
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.core.security import create_access_token
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.care_connection import CareConnection
from app.models.doctor_verification import DoctorVerification
from app.models.user import User
from app.services.ct_screening_service import CtScreeningService
from app.services.medical_document_scanner import MedicalDocumentScanner
from app.services.medical_document_storage import MedicalDocumentStorage

client = TestClient(app)


def _create_connected_users(*, specialty: str = "Radiology") -> tuple[str, dict[str, str], dict[str, str]]:
    init_db()
    patient_id = str(uuid4())
    doctor_id = str(uuid4())
    with SessionLocal() as session:
        session.add(
            User(
                id=patient_id,
                email=f"ct-patient-{patient_id[:8]}@example.test",
                password_hash="not-a-real-hash",
                full_name="CT Patient",
                role="patient",
            )
        )
        session.add(
            User(
                id=doctor_id,
                email=f"ct-doctor-{doctor_id[:8]}@example.test",
                password_hash="not-a-real-hash",
                full_name="Dr. CT",
                role="doctor",
            )
        )
        session.add(
            DoctorVerification(
                id=str(uuid4()),
                doctor_id=doctor_id,
                specialty=specialty,
                license_number=f"CTLIC-{doctor_id[:8]}",
                issuing_region="IN-MH",
                status="approved",
            )
        )
        session.add(
            CareConnection(
                id=str(uuid4()),
                patient_id=patient_id,
                doctor_id=doctor_id,
                status="accepted",
            )
        )
        session.commit()
    return (
        patient_id,
        {"Authorization": f"Bearer {create_access_token(doctor_id)}"},
        {"Authorization": f"Bearer {create_access_token(patient_id)}"},
    )


def _fake_nifti_gz_bytes() -> bytes:
    header = bytearray(348)
    header[0:4] = (348).to_bytes(4, "little")
    return gzip.compress(bytes(header) + b"\x00" * 64)


def _fake_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (256, 256), color=(120, 120, 120)).save(buf, format="PNG")
    return buf.getvalue()


def _enable_ct(monkeypatch) -> None:
    monkeypatch.setattr(settings, "environment", "staging")
    monkeypatch.setattr(settings, "ct_screening_enabled", True)
    monkeypatch.setattr(settings, "ct_screening_model_license_acknowledged", True)
    monkeypatch.setattr(settings, "ct_screening_retention_days", 30)
    monkeypatch.setattr(MedicalDocumentScanner, "scan", staticmethod(lambda content: None))
    monkeypatch.setattr(MedicalDocumentStorage, "upload", staticmethod(lambda **kwargs: None))
    monkeypatch.setattr(MedicalDocumentStorage, "remove", staticmethod(lambda **kwargs: None))


def test_ct_screening_disabled_by_default(monkeypatch) -> None:
    monkeypatch.setattr(settings, "ct_screening_enabled", False)
    patient_id, doctor_headers, _ = _create_connected_users()
    res = client.post(
        "/api/v1/ct-screening/studies",
        headers=doctor_headers,
        data={"patient_id": patient_id, "body_region": "chest"},
        files={"file": ("scan.nii.gz", _fake_nifti_gz_bytes(), "application/gzip")},
    )
    assert res.status_code == 503
    assert "disabled" in res.json()["detail"].lower()


def test_ct_license_gate_is_required(monkeypatch) -> None:
    monkeypatch.setattr(settings, "environment", "staging")
    monkeypatch.setattr(settings, "ct_screening_enabled", True)
    monkeypatch.setattr(settings, "ct_screening_model_license_acknowledged", False)
    patient_id, doctor_headers, _ = _create_connected_users()
    res = client.post(
        "/api/v1/ct-screening/studies",
        headers=doctor_headers,
        data={"patient_id": patient_id, "body_region": "chest"},
        files={"file": ("scan.nii.gz", _fake_nifti_gz_bytes(), "application/gzip")},
    )
    assert res.status_code == 503
    assert "model-weight terms" in res.json()["detail"]


def test_production_blocks_ct_screening() -> None:
    with pytest.raises(ValidationError, match="cannot be enabled in production"):
        Settings(
            environment="production",
            jwt_secret="x" * 48,
            mfa_encryption_key="a" * 44,
            ct_screening_enabled=True,
        )


def test_ct_missing_bundle_fails_without_fake_scores_and_allows_review(monkeypatch) -> None:
    _enable_ct(monkeypatch)
    monkeypatch.setattr(settings, "ct_screening_model_bundle_path", None)
    patient_id, doctor_headers, _ = _create_connected_users()

    upload = client.post(
        "/api/v1/ct-screening/studies",
        headers=doctor_headers,
        data={"patient_id": patient_id, "body_region": "chest"},
        files={"file": ("chest.nii.gz", _fake_nifti_gz_bytes(), "application/gzip")},
    )
    assert upload.status_code == 201, upload.text
    study = upload.json()
    assert study["analysis_status"] == "AI Analysis Failed"
    assert study["model_outputs"] is None
    assert "CT_SCREENING_MODEL_BUNDLE_PATH" in (study["quality_warning"] or "")

    review = client.post(
        f"/api/v1/ct-screening/studies/{study['id']}/review",
        headers=doctor_headers,
        json={
            "verified_findings": ["No acute finding"],
            "interpretation": "Independent radiologist review completed without AI output.",
        },
    )
    assert review.status_code == 200, review.text
    reviewed = review.json()
    assert reviewed["review_status"] == "Reviewed by Radiologist"
    assert reviewed["final_report_id"] is not None


def test_ct_inference_happy_path_and_2d_key_slice(monkeypatch) -> None:
    _enable_ct(monkeypatch)
    monkeypatch.setattr(
        CtScreeningService,
        "_infer",
        staticmethod(
            lambda content, *, extension, body_region: [
                {"label": "Lung Nodule (candidate #1)", "score": 0.62, "flagged": True},
            ]
        ),
    )
    patient_id, doctor_headers, patient_headers = _create_connected_users()

    # 3D NIfTI volume runs real inference hook.
    upload_3d = client.post(
        "/api/v1/ct-screening/studies",
        headers=doctor_headers,
        data={"patient_id": patient_id, "body_region": "chest"},
        files={"file": ("chest.nii.gz", _fake_nifti_gz_bytes(), "application/gzip")},
    )
    assert upload_3d.status_code == 201, upload_3d.text
    body_3d = upload_3d.json()
    assert body_3d["analysis_status"] == "AI Analysis Completed"
    assert body_3d["model_outputs"][0]["flagged"] is True

    # 2D PNG key slice skips 3D AI honestly and awaits radiologist review.
    upload_2d = client.post(
        "/api/v1/ct-screening/studies",
        headers=doctor_headers,
        data={"patient_id": patient_id, "body_region": "chest"},
        files={"file": ("slice.png", _fake_png_bytes(), "image/png")},
    )
    assert upload_2d.status_code == 201, upload_2d.text
    body_2d = upload_2d.json()
    assert body_2d["analysis_status"] == "2D Slice (No 3D AI)"
    assert body_2d["status"] == "Awaiting Radiologist Review"
    assert body_2d["model_outputs"] is None

    listed = client.get("/api/v1/ct-screening/studies", headers=patient_headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 2
