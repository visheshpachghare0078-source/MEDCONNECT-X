"""Tests for guarded X-ray screening persistence, access, and radiologist review."""

from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.core.config import settings
from app.core.security import create_access_token
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.care_connection import CareConnection
from app.models.doctor_verification import DoctorVerification
from app.models.medical_record import MedicalRecord
from app.models.user import User
from app.models.xray_study import XrayStudy
from app.services.errors import XrayModelUnavailableError
from app.services.xray_screening_service import XrayScreeningService

client = TestClient(app)


def _image_bytes() -> bytes:
    image = Image.new("L", (256, 256), color=32)
    draw = ImageDraw.Draw(image)
    draw.rectangle((30, 30, 225, 225), fill=210)
    draw.line((30, 128, 225, 128), fill=70, width=8)
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _create_connected_users() -> tuple[str, dict[str, str], str]:
    patient_id, doctor_id = str(uuid4()), str(uuid4())
    with SessionLocal() as session:
        session.add_all(
            [
                User(
                    id=patient_id,
                    email=f"xray-patient-{patient_id}@example.test",
                    full_name="Screening Patient",
                    role="patient",
                    password_hash="test-only-hash",
                ),
                User(
                    id=doctor_id,
                    email=f"xray-doctor-{doctor_id}@example.test",
                    full_name="Radiology Doctor",
                    role="doctor",
                    password_hash="test-only-hash",
                ),
            ]
        )
        session.add(
            CareConnection(
                id=str(uuid4()),
                patient_id=patient_id,
                doctor_id=doctor_id,
                status="accepted",
            )
        )
        session.add(
            DoctorVerification(
                id=str(uuid4()),
                doctor_id=doctor_id,
                specialty="Radiology",
                license_number="test-license",
                issuing_region="test-region",
                status="approved",
            )
        )
        session.commit()
    return patient_id, {"Authorization": f"Bearer {create_access_token(doctor_id)}"}, doctor_id


def _create_non_radiologist_connection(patient_id: str) -> dict[str, str]:
    doctor_id = str(uuid4())
    with SessionLocal() as session:
        session.add(
            User(
                id=doctor_id,
                email=f"xray-non-radiologist-{doctor_id}@example.test",
                role="doctor",
                password_hash="test-only-hash",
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
        session.add(
            DoctorVerification(
                id=str(uuid4()),
                doctor_id=doctor_id,
                specialty="Internal Medicine",
                license_number="test-license",
                issuing_region="test-region",
                status="approved",
            )
        )
        session.commit()
    return {"Authorization": f"Bearer {create_access_token(doctor_id)}"}


def setup_function() -> None:
    init_db()
    with SessionLocal() as session:
        session.query(XrayStudy).delete(synchronize_session=False)
        session.query(MedicalRecord).filter(
            MedicalRecord.title == "Radiologist-verified chest X-ray report"
        ).delete(synchronize_session=False)
        session.commit()


def _stub_safe_upload(monkeypatch, outputs: list[dict[str, object]]) -> None:
    monkeypatch.setattr(settings, "xray_screening_enabled", True)
    monkeypatch.setattr(settings, "xray_screening_model_license_acknowledged", True)
    monkeypatch.setattr(settings, "xray_screening_retention_days", 30)
    monkeypatch.setattr(
        "app.services.xray_screening_service.MedicalDocumentScanner.scan",
        lambda _content: None,
    )
    monkeypatch.setattr(
        "app.services.xray_screening_service.MedicalDocumentStorage.upload",
        lambda **_kwargs: None,
    )
    monkeypatch.setattr(
        XrayScreeningService,
        "_infer",
        staticmethod(lambda _content: outputs),
    )


def test_upload_requires_private_scanning_model_output_and_radiologist_review(
    monkeypatch,
) -> None:
    flagged_output = [{"label": "Consolidation", "score": 0.71, "flagged": True}]
    _stub_safe_upload(monkeypatch, flagged_output)
    patient_id, doctor_headers, doctor_id = _create_connected_users()

    uploaded = client.post(
        "/api/v1/xray-screening/studies",
        headers=doctor_headers,
        data={"patient_id": patient_id},
        files={"file": ("sample.png", _image_bytes(), "image/png")},
    )
    assert uploaded.status_code == 201, uploaded.text
    result = uploaded.json()
    study_id = result["id"]
    assert result["status"] == "Awaiting Radiologist Review"
    assert result["analysis_status"] == "AI Analysis Completed"
    assert result["analyzed_at"] >= result["created_at"]
    assert result["model_outputs"] == flagged_output
    assert "image_storage_key" not in result
    patient_read = client.get(
        f"/api/v1/xray-screening/studies/{study_id}",
        headers={"Authorization": f"Bearer {create_access_token(patient_id)}"},
    )
    assert patient_read.status_code == 200

    monkeypatch.setattr(
        "app.services.xray_screening_service.MedicalDocumentStorage.create_download_url",
        lambda **_kwargs: "https://private.example.test/temporary-signed-object",
    )
    image_link = client.post(
        f"/api/v1/xray-screening/studies/{study_id}/image-link",
        headers=doctor_headers,
    )
    assert image_link.status_code == 200
    assert "temporary-signed-object" in image_link.json()["url"]

    with SessionLocal() as session:
        unrelated_id = str(uuid4())
        session.add(
            User(
                id=unrelated_id,
                email=f"xray-unrelated-{unrelated_id}@example.test",
                role="patient",
                password_hash="test-only-hash",
            )
        )
        session.commit()
    unauthorized = client.get(
        f"/api/v1/xray-screening/studies/{study_id}",
        headers={"Authorization": f"Bearer {create_access_token(unrelated_id)}"},
    )
    assert unauthorized.status_code == 404

    non_radiologist = client.post(
        f"/api/v1/xray-screening/studies/{study_id}/review",
        headers=_create_non_radiologist_connection(patient_id),
        json={
            "verified_findings": [],
            "interpretation": "Should not be accepted.",
        },
    )
    assert non_radiologist.status_code == 404

    reviewed = client.post(
        f"/api/v1/xray-screening/studies/{study_id}/review",
        headers=doctor_headers,
        json={
            "verified_findings": ["Modified finding"],
            "interpretation": "Independent radiologist interpretation.",
            "comments": "Original image reviewed.",
        },
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["status"] == "Reviewed by Radiologist"
    assert reviewed.json()["review_status"] == "Reviewed by Radiologist"
    assert reviewed.json()["verified_findings"] == ["Modified finding"]
    duplicate_review = client.post(
        f"/api/v1/xray-screening/studies/{study_id}/review",
        headers=doctor_headers,
        json={
            "verified_findings": [],
            "interpretation": "A second report should not overwrite the first.",
        },
    )
    assert duplicate_review.status_code == 409
    assert reviewed.json()["final_report_id"]
    with SessionLocal() as session:
        report = session.get(MedicalRecord, reviewed.json()["final_report_id"])
        assert report is not None
        assert report.patient_id == patient_id
        assert report.created_by_user_id == doctor_id
        assert "Independent radiologist interpretation." in report.notes
        assert "Modified finding" in report.notes
        assert "Original image reviewed." in report.notes
        from app.services.privacy_fulfillment_service import _collect_export

        patient_export = _collect_export(session, patient_id)
        assert patient_export.xray_studies[0]["id"] == study_id
        assert "image_storage_key" not in patient_export.xray_studies[0]
    with SessionLocal() as session:
        connection_id = (
            session.query(CareConnection.id)
            .filter_by(patient_id=patient_id, doctor_id=doctor_id)
            .scalar()
        )
    report_history = client.get(
        f"/api/v1/connections/{connection_id}/medical-records",
        headers=doctor_headers,
    )
    assert report_history.status_code == 200
    assert any(item["id"] == reviewed.json()["final_report_id"] for item in report_history.json())

    with SessionLocal() as session:
        study = session.get(XrayStudy, study_id)
        assert study is not None
        image_storage_key = study.image_storage_key
        study.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        session.commit()
    expired_access = client.get(
        f"/api/v1/xray-screening/studies/{study_id}",
        headers=doctor_headers,
    )
    assert expired_access.status_code == 404
    monkeypatch.setattr(settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(settings, "supabase_service_role_key", "test-service-role")
    removed_keys: list[str] = []
    monkeypatch.setattr(
        "app.services.medical_document_service.MedicalDocumentStorage.remove",
        lambda *, storage_key: removed_keys.append(storage_key),
    )
    from app.services.medical_document_service import MedicalDocumentService

    assert MedicalDocumentService.purge_expired(limit=100) >= 1
    assert image_storage_key in removed_keys
    with SessionLocal() as session:
        assert session.get(XrayStudy, study_id) is None
        assert session.get(MedicalRecord, reviewed.json()["final_report_id"]) is not None


def test_invalid_images_and_unavailable_model_fail_without_fake_outputs(monkeypatch) -> None:
    _stub_safe_upload(monkeypatch, [])
    patient_id, doctor_headers, _ = _create_connected_users()
    unsupported = client.post(
        "/api/v1/xray-screening/studies",
        headers=doctor_headers,
        data={"patient_id": patient_id},
        files={"file": ("document.txt", b"not an image", "text/plain")},
    )
    assert unsupported.status_code == 422
    corrupted = client.post(
        "/api/v1/xray-screening/studies",
        headers=doctor_headers,
        data={"patient_id": patient_id},
        files={"file": ("corrupt.png", b"\x89PNG\r\n\x1a\nbroken", "image/png")},
    )
    assert corrupted.status_code == 422

    def unavailable(_content: bytes) -> list[dict[str, object]]:
        raise XrayModelUnavailableError("weights unavailable")

    monkeypatch.setattr(XrayScreeningService, "_infer", staticmethod(unavailable))
    failed = client.post(
        "/api/v1/xray-screening/studies",
        headers=doctor_headers,
        data={"patient_id": patient_id},
        files={"file": ("sample.png", _image_bytes(), "image/png")},
    )
    assert failed.status_code == 201, failed.text
    assert failed.json()["status"] == "AI Analysis Failed"
    assert failed.json()["analysis_status"] == "AI Analysis Failed"
    assert failed.json()["model_outputs"] is None
    reviewed = client.post(
        f"/api/v1/xray-screening/studies/{failed.json()['id']}/review",
        headers=doctor_headers,
        json={
            "verified_findings": [],
            "interpretation": "Independent review completed without AI output.",
        },
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["analysis_status"] == "AI Analysis Failed"
    assert reviewed.json()["status"] == "Reviewed by Radiologist"


def test_screening_is_disabled_by_default(monkeypatch) -> None:
    monkeypatch.setattr(settings, "xray_screening_enabled", False)
    patient_id, doctor_headers, _ = _create_connected_users()
    response = client.post(
        "/api/v1/xray-screening/studies",
        headers=doctor_headers,
        data={"patient_id": patient_id},
        files={"file": ("sample.png", _image_bytes(), "image/png")},
    )
    assert response.status_code == 503
    assert "disabled" in response.json()["detail"].lower()


def test_model_license_review_gate_is_required(monkeypatch) -> None:
    monkeypatch.setattr(settings, "xray_screening_enabled", True)
    monkeypatch.setattr(settings, "xray_screening_model_license_acknowledged", False)
    patient_id, doctor_headers, _ = _create_connected_users()
    response = client.post(
        "/api/v1/xray-screening/studies",
        headers=doctor_headers,
        data={"patient_id": patient_id},
        files={"file": ("sample.png", _image_bytes(), "image/png")},
    )
    assert response.status_code == 503
    assert "model-weight terms" in response.json()["detail"]


def test_production_blocks_xray_screening() -> None:
    import pytest
    from pydantic import ValidationError
    from app.core.config import Settings

    with pytest.raises(ValidationError, match="cannot be enabled in production"):
        Settings(
            environment="production",
            jwt_secret="x" * 48,
            mfa_encryption_key="a" * 44,
            xray_screening_enabled=True,
        )


def test_render_blueprint_keeps_xray_and_scanning_safely_disabled() -> None:
    from pathlib import Path

    blueprint = (Path(__file__).parents[2] / "render.yaml").read_text(encoding="utf-8")
    assert 'key: ENVIRONMENT\n        value: staging' in blueprint
    assert 'key: MEDICAL_DOCUMENT_SCAN_ENABLED\n        value: "false"' in blueprint
    assert 'key: XRAY_SCREENING_ENABLED\n        value: "false"' in blueprint
    assert 'key: XRAY_SCREENING_MODEL_LICENSE_ACKNOWLEDGED\n        value: "false"' in blueprint
    assert 'key: XRAY_SCREENING_RETENTION_DAYS\n        value: "0"' in blueprint
    assert "value: clamav" not in blueprint.lower()
