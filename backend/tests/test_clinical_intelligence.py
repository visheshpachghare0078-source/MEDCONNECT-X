"""Integration and functional verification for Clinical AI, NLP, Safety, and Vitals."""

from app.ai.nlp_engine import NLPEngine
from app.safety.safety_engine import HealthcareSafetyEngine
from app.ai.ocr_engine import ClinicalOCREngine
from app.ml.clinical_ml_pipeline import ClinicalMLPipeline
from app.ml.deep_learning_engine import DeepLearningEngine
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


def test_nlp_smart_intake_extracts_explicit_allergy_and_medication():
    statement = "I have a headache. Allergic to penicillin. Taking metformin 500mg."
    res = NLPEngine.extract_structured_intake(statement)

    assert res.allergies_mentioned == ["penicillin"]
    assert res.current_medications_mentioned == ["metformin 500mg"]
    assert "Allergy status is not recorded." not in res.missing_information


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


def test_ml_pipeline_supervised_training_and_evaluation():
    # Synthetic verified clinical features: [age, systolic_bp, diastolic_bp, heart_rate, blood_glucose, bmi, sp_o2]
    features = [
        [25.0, 118.0, 78.0, 70.0, 90.0, 22.0, 99.0],
        [28.0, 120.0, 80.0, 72.0, 95.0, 23.5, 98.0],
        [32.0, 122.0, 81.0, 75.0, 98.0, 24.0, 98.0],
        [30.0, 115.0, 76.0, 68.0, 88.0, 21.5, 99.0],
        [35.0, 121.0, 79.0, 71.0, 92.0, 23.0, 99.0],
        [62.0, 165.0, 102.0, 92.0, 185.0, 32.5, 93.0],
        [68.0, 170.0, 105.0, 96.0, 210.0, 34.0, 91.0],
        [59.0, 158.0, 98.0, 88.0, 160.0, 31.0, 94.0],
        [71.0, 175.0, 110.0, 98.0, 225.0, 35.5, 90.0],
        [65.0, 162.0, 100.0, 90.0, 175.0, 33.0, 92.0],
        [27.0, 119.0, 78.0, 70.0, 91.0, 22.2, 99.0],
        [64.0, 168.0, 104.0, 94.0, 195.0, 33.8, 91.5],
    ]
    labels = [0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 0, 1]

    # Test Random Forest
    rf_res = ClinicalMLPipeline.train_and_evaluate_risk_model(features, labels, algorithm="random_forest")
    assert rf_res["success"] is True
    assert rf_res["algorithm"] == "random_forest"
    assert "accuracy" in rf_res["metrics"]
    assert "confusion_matrix" in rf_res["metrics"]
    assert "feature_importance" in rf_res
    assert len(rf_res["feature_importance"]) > 0

    # Test Logistic Regression
    lr_res = ClinicalMLPipeline.train_and_evaluate_risk_model(features, labels, algorithm="logistic_regression")
    assert lr_res["success"] is True
    assert lr_res["algorithm"] == "logistic_regression"
    assert "precision" in lr_res["metrics"]
    assert "recall" in lr_res["metrics"]

    # Test Gradient Boosting
    gb_res = ClinicalMLPipeline.train_and_evaluate_risk_model(features, labels, algorithm="gradient_boosting")
    assert gb_res["success"] is True
    assert gb_res["algorithm"] == "gradient_boosting"


def test_ml_pipeline_unsupervised_clustering_and_pca():
    features = [
        [25.0, 118.0, 78.0, 70.0, 90.0, 22.0, 99.0],
        [28.0, 120.0, 80.0, 72.0, 95.0, 23.5, 98.0],
        [32.0, 122.0, 81.0, 75.0, 98.0, 24.0, 98.0],
        [62.0, 165.0, 102.0, 92.0, 185.0, 32.5, 93.0],
        [68.0, 170.0, 105.0, 96.0, 210.0, 34.0, 91.0],
        [71.0, 175.0, 110.0, 98.0, 225.0, 35.5, 90.0],
    ]

    # K-Means clustering
    kmeans_res = ClinicalMLPipeline.cluster_patient_cohort(features, n_clusters=2, algorithm="kmeans")
    assert kmeans_res["success"] is True
    assert kmeans_res["clusters_identified"] == 2
    assert len(kmeans_res["patient_points"]) == 6
    assert "pca_explained_variance_ratio" in kmeans_res
    # Coordinates check
    assert "x" in kmeans_res["patient_points"][0]
    assert "y" in kmeans_res["patient_points"][0]
    assert "cluster" in kmeans_res["patient_points"][0]

    # DBSCAN clustering
    dbscan_res = ClinicalMLPipeline.cluster_patient_cohort(features, algorithm="dbscan")
    assert dbscan_res["success"] is True
    assert len(dbscan_res["patient_points"]) == 6


def test_deep_learning_ann_biomarker_evaluation():
    # Single patient feature vector [age, sys, dia, hr, glucose, bmi, spo2]
    patient_biomarkers = [55.0, 142.0, 90.0, 82.0, 130.0, 28.5, 96.0]
    res = DeepLearningEngine.evaluate_tabular_risk_ann(patient_biomarkers)

    assert res["model_architecture"] == "PyTorch-ClinicalANN"
    assert 0.0 <= res["risk_probability"] <= 1.0
    assert res["risk_tier"] in ["low", "moderate", "high"]
    assert "clinical_disclaimer" in res


def test_deep_learning_sequential_vitals_lstm():
    # Sequence of 5 consecutive vital sets: [heart_rate, systolic_bp, diastolic_bp, sp_o2]
    trajectory = [
        [72.0, 120.0, 80.0, 98.0],
        [75.0, 124.0, 82.0, 97.0],
        [82.0, 132.0, 86.0, 96.0],
        [90.0, 145.0, 92.0, 94.0],
        [105.0, 160.0, 98.0, 91.0],
    ]
    res = DeepLearningEngine.evaluate_sequential_vitals_lstm(trajectory)

    assert res["success"] is True
    assert res["model_architecture"] == "PyTorch-BiLSTM"
    assert res["sequence_length"] == 5
    assert 0.0 <= res["acute_trajectory_risk"] <= 1.0
    assert res["clinical_trend_status"] in ["stable", "subtle_drift", "deteriorating_trajectory"]


def test_patient_medical_timeline_endpoint():
    from datetime import datetime, timezone
    from uuid import uuid4
    from fastapi.testclient import TestClient
    from app.main import app
    from app.core.security import create_access_token
    from app.db.session import SessionLocal, init_db
    from app.models.clinical_intelligence import ClinicalAlert
    from app.models.care_connection import CareConnection
    from app.models.user import User

    init_db()
    doc_id = f"doc-{uuid4().hex[:8]}"
    pat_id = f"pat-{uuid4().hex[:8]}"
    with SessionLocal() as session:
        session.add(
            User(
                id=doc_id,
                email=f"{doc_id}@example.test",
                full_name="Dr. Test Specialist",
                role="doctor",
                password_hash="test-only-hash",
            )
        )
        session.add(
            User(
                id=pat_id,
                email=f"{pat_id}@example.test",
                full_name="Test Patient",
                role="patient",
                password_hash="test-only-hash",
            )
        )
        session.add(
            CareConnection(
                id=f"connection-{uuid4().hex[:8]}",
                patient_id=pat_id,
                doctor_id=doc_id,
                status="accepted",
                requested_at=datetime.now(timezone.utc),
            )
        )
        session.commit()
        session.add(
            ClinicalAlert(
                id=f"alert-{uuid4().hex[:8]}",
                patient_id=pat_id,
                alert_type="vital_range",
                severity="urgent",
                title="High heart rate",
                description="Heart rate is above the safe range.",
                supporting_data_json="{}",
            )
        )
        session.commit()

    client = TestClient(app)
    doctor_token = create_access_token(doc_id)
    response = client.get(
        f"/api/v1/patients/{pat_id}/timeline",
        headers={"Authorization": f"Bearer {doctor_token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["patient_id"] == pat_id
    assert "timeline" in data
    assert isinstance(data["timeline"], list)
    assert data["timeline"][0]["details"] == "Heart rate is above the safe range."
    assert data["timeline"][0]["is_acknowledged"] is False
