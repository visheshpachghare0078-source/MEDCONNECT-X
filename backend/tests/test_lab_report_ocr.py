"""Automated tests for table-aware lab report OCR and medical record compatibility."""

from __future__ import annotations

import io
from datetime import date
from uuid import uuid4

import pytesseract
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.ai.ocr_engine import ClinicalOCREngine
from app.core.security import create_access_token
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.medical_record import MedicalRecord
from app.models.rate_limit_bucket import RateLimitBucket
from app.models.user import User

client = TestClient(app)


def setup_function() -> None:
    init_db()
    with SessionLocal() as session:
        session.query(MedicalRecord).delete(synchronize_session=False)
        session.query(RateLimitBucket).delete(synchronize_session=False)
        session.commit()


def _patient_headers() -> tuple[str, dict[str, str]]:
    patient_id = str(uuid4())
    with SessionLocal() as session:
        session.add(
            User(
                id=patient_id,
                email=f"ocr-{patient_id}@example.test",
                full_name="OCR Patient",
                role="patient",
                password_hash="test-only-hash",
            )
        )
        session.commit()
    return patient_id, {"Authorization": f"Bearer {create_access_token(patient_id)}"}


def test_parse_all_six_synthetic_report_rows_with_ocr_variants() -> None:
    raw_text = """
    TEST NAME RESULT REFERENCE
    Hemoglobin 14.2 g/dL 13.0 - 17.0
    Fasting Blood Glucose 110 mg/dL 70 - 100
    HbAlc 6.0% Below 5.7%
    Platelet
    Count 250,000 /cumm 150,000 - 450,000
    Serum Creatinine 0.9 mg/dL 0.7 - 1.3
    Total Cholesterol 185 mg/dL Below 200
    """
    parsed = ClinicalOCREngine.parse_lab_values(raw_text)
    by_name = {item["test_name"]: item["measured_value"] for item in parsed}

    assert len(parsed) == 6
    assert by_name == {
        "Hemoglobin": 14.2,
        "Fasting Blood Glucose": 110.0,
        "HbA1c": 6.0,
        "Platelet Count": 250000.0,
        "Serum Creatinine": 0.9,
        "Total Cholesterol": 185.0,
    }


def test_column_major_ocr_boxes_reconstruct_all_six_rows(monkeypatch) -> None:
    # Simulate Tesseract returning word boxes in column-major order (all labels,
    # then all results, then all reference ranges) on a synthetic report image.
    img = Image.new("RGB", (600, 320), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), "LABORATORY REPORT", fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    sample_bytes = buf.getvalue()

    rows = [
        (80, ["Hemoglobin", "14.2", "g/dL", "13.0", "-", "17.0"]),
        (115, ["Fasting", "Blood", "Glucose", "110", "mg/dL", "70", "-", "100"]),
        (150, ["HbAlc", "6.0%", "Below", "5.7%"]),
        (185, ["Platelet", "Count", "250,000", "/cumm", "150,000", "-", "450,000"]),
        (220, ["Serum", "Creatinine", "0.9", "mg/dL", "0.7", "-", "1.3"]),
        (255, ["Total", "Cholesterol", "185", "mg/dL", "Below", "200"]),
    ]
    # Emit left column first, then middle/right columns to test y-row reconstruction.
    texts, lefts, tops, heights = [], [], [], []
    for y, tokens in rows:
        texts.append(tokens[0])
        lefts.append(30)
        tops.append(y)
        heights.append(18)
    for y, tokens in rows:
        x = 120
        for tok in tokens[1:]:
            texts.append(tok)
            lefts.append(x)
            tops.append(y + 1)
            heights.append(18)
            x += 75

    fake_data = {"text": texts, "left": lefts, "top": tops, "height": heights}
    monkeypatch.setattr(pytesseract, "image_to_data", lambda *a, **kw: fake_data)

    extracted_text = ClinicalOCREngine.extract_text_from_bytes(sample_bytes)
    parsed = ClinicalOCREngine.parse_lab_values(extracted_text)
    by_name = {item["test_name"]: item["measured_value"] for item in parsed}

    assert len(parsed) == 6
    assert by_name["Hemoglobin"] == 14.2
    assert by_name["Fasting Blood Glucose"] == 110.0
    assert by_name["HbA1c"] == 6.0
    assert by_name["Platelet Count"] == 250000.0
    assert by_name["Serum Creatinine"] == 0.9
    assert by_name["Total Cholesterol"] == 185.0


def test_reference_ranges_and_unrecognized_text_are_never_guessed() -> None:
    only_ranges = """
    Hemoglobin 13.0 - 17.0 g/dL
    Fasting Blood Glucose 70 - 100 mg/dL
    HbA1c Below 5.7%
    Platelet Count 150,000 - 450,000 /cumm
    Serum Creatinine 0.7 - 1.3 mg/dL
    Total Cholesterol Below 200 mg/dL
    """
    assert ClinicalOCREngine.parse_lab_values(only_ranges) == []
    assert ClinicalOCREngine.parse_lab_values("Random clinic receipt\nThank you") == []


def test_save_medical_record_without_recorded_on_defaults_to_today() -> None:
    _, headers = _patient_headers()
    res = client.post(
        "/api/v1/medical-records",
        headers=headers,
        json={
            "title": "Legacy Mobile Lab Save",
            "category": "lab_result",
            "notes": "Hemoglobin 14.2 g/dL",
        },
    )
    assert res.status_code == 201, res.text
    assert res.json()["recorded_on"] == date.today().isoformat()
