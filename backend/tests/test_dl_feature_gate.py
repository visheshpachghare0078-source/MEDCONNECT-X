import pytest
from fastapi import HTTPException

from app.api.v1.routes import clinical_intelligence


def test_deep_learning_endpoint_is_disabled_by_default(monkeypatch):
    monkeypatch.setattr(clinical_intelligence.settings, "ai_features_enabled", False)

    with pytest.raises(HTTPException) as error:
        clinical_intelligence.evaluate_risk_ann(
            clinical_intelligence.DLEvaluateANNRequest(features=[1.0, 2.0]),
            current_user=None,
        )

    assert error.value.status_code == 503


def test_deep_learning_endpoint_runs_only_when_enabled(monkeypatch):
    monkeypatch.setattr(clinical_intelligence.settings, "ai_features_enabled", True)
    monkeypatch.setattr(clinical_intelligence.settings, "dl_inference_enabled", True)

    result = clinical_intelligence.evaluate_risk_ann(
        clinical_intelligence.DLEvaluateANNRequest(features=[1.0, 2.0]),
        current_user=None,
    )

    assert result["model_architecture"] == "PyTorch-ClinicalANN"


def test_deep_learning_requires_its_own_feature_flag(monkeypatch):
    monkeypatch.setattr(clinical_intelligence.settings, "ai_features_enabled", True)
    monkeypatch.setattr(clinical_intelligence.settings, "dl_inference_enabled", False)

    with pytest.raises(HTTPException) as error:
        clinical_intelligence.evaluate_risk_ann(
            clinical_intelligence.DLEvaluateANNRequest(features=[1.0, 2.0]),
            current_user=None,
        )

    assert error.value.status_code == 503
    assert error.value.detail == "Deep-learning inference is not enabled."
