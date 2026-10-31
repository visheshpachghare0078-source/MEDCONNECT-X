"""Integration and functional verification for Clinical AI, NLP, Safety, and Vitals."""

import pytest
from app.ai.nlp_engine import NLPEngine
from app.safety.safety_engine import HealthcareSafetyEngine
from app.ai.ocr_engine import ClinicalOCREngine
from app.ml.predictive_analytics import HealthcareAnalyticsEngine


def test_nlp_smart_intake_english():
    statement = "I have had a severe headache and fever for 3 days."
    res = NLPEngine.extract_structured_intake(statement)

    assert res.detected_language == "en"
    assert res.duration_overall == "3 days"
    assert len(res.symptoms) >= 2
    symptom_names = [s.name for s in res.symptoms]
    assert "Headache" in symptom_names
    assert "Fever" in symptom_names
    assert res.symptoms[0].severity == "severe"


def test_nlp_smart_intake_hindi():
    statement = "Mujhe kal se tez bukhar aur khasi hai."
    res = NLPEngine.extract_structured_intake(statement)

    symptom_names = [s.name for s in res.symptoms]
    assert "Fever" in symptom_names
    assert "Cough" in symptom_names
    assert res.symptoms[0].severity == "severe"


def test_nlp_smart_intake_marathi():
    statement = "मला तीन दिवस खूप डोकेदुखी आणि मळमळ होत आहे."
    res = NLPEngine.extract_structured_intake(statement)

    assert res.detected_language == "mr"
    symptom_names = [s.name for s in res.symptoms]
    assert "Headache" in symptom_names
    assert "Nausea / Vomiting" in symptom_names


def test_safety_engine_vital_screening():
    # Normal BP
    assert HealthcareSafetyEngine.evaluate_vital("bp_systolic", 120.0) is None

    # Hypertensive crisis (Urgent)
    high_bp = HealthcareSafetyEngine.evaluate_vital("bp_systolic", 185.0)
    assert high_bp is not None
    assert high_bp["severity"] == "urgent"
    assert high_bp["vital_type"] == "bp_systolic"

    # Hypoxemia (Urgent)
    low_spo2 = HealthcareSafetyEngine.evaluate_vital("sp_o2", 88.0)
    assert low_spo2 is not None
    assert low_spo2["severity"] == "urgent"


def test_safety_engine_drug_interactions():
    meds = ["Aspirin 75mg", "Warfarin 5mg", "Metformin 500mg"]
    alerts = HealthcareSafetyEngine.check_medication_interactions(meds)

    assert len(alerts) >= 1
    assert any("Bleeding" in a["title"] for a in alerts)
    assert alerts[0]["severity"] == "urgent"


def test_safety_engine_allergy_conflict():
    allergies = ["penicillin"]
    prescribed = "Amoxicillin 500mg"
    alerts = HealthcareSafetyEngine.check_allergies(prescribed, allergies)

    assert len(alerts) >= 1
    assert alerts[0]["severity"] == "urgent"
    assert "PENICILLIN" in alerts[0]["title"]


def test_ocr_lab_value_parsing():
    sample_ocr_text = """
    CENTRAL PATHOLOGY LABORATORY REPORT
    Patient: John Doe   Date: 2026-10-24
    Hemoglobin : 14.5 g/dL
    Glucose Fasting: 110 mg/dL
    Serum Creatinine: 0.95 mg/dL
    HbA1c: 6.2 %
    """
    parsed = ClinicalOCREngine.parse_lab_values(sample_ocr_text)
    test_names = [p["test_name"] for p in parsed]

    assert "Hemoglobin" in test_names
    assert "Fasting Blood Glucose" in test_names
    assert "Serum Creatinine" in test_names
    assert "HbA1c" in test_names

    hb_metric = next(p for p in parsed if p["test_name"] == "Hemoglobin")
    assert hb_metric["measured_value"] == 14.5
    assert hb_metric["unit"] == "g/dL"


def test_predictive_vital_anomaly_detection():
    # Stable baseline followed by acute spike
    readings = [72.0, 74.0, 71.0, 73.0, 70.0, 72.0, 140.0]
    result = HealthcareAnalyticsEngine.detect_vital_anomalies(readings)

    assert result["has_anomaly"] is True
    assert result["z_score"] > 2.5
