import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1.routes import clinical_intelligence


def test_synthetic_summary_requires_explicit_confirmation():
    with pytest.raises(HTTPException) as error:
        asyncio.run(
            clinical_intelligence.generate_synthetic_summary(
                clinical_intelligence.SyntheticSummaryRequest(
                    statement="Synthetic headache example.",
                    synthetic_data_confirmed=False,
                ),
                SimpleNamespace(id="doctor-test", role="doctor"),
            )
        )

    assert error.value.status_code == 422


def test_synthetic_summary_validates_structured_llm_output(monkeypatch):
    monkeypatch.setattr(
        clinical_intelligence,
        "enforce_user_rate_limit",
        lambda *args, **kwargs: None,
    )
    class _FakeClient:
        def is_configured(self):
            return True

        async def generate_structured_json(self, **kwargs):
            return {
                "summary": "Synthetic summary.",
                "observed_symptoms": ["headache"],
                "missing_information": ["duration"],
            }

    monkeypatch.setattr(clinical_intelligence, "llm_client", _FakeClient())
    response = asyncio.run(
        clinical_intelligence.generate_synthetic_summary(
            clinical_intelligence.SyntheticSummaryRequest(
                statement="Synthetic headache example.",
                synthetic_data_confirmed=True,
            ),
            SimpleNamespace(id="doctor-test", role="doctor"),
        )
    )

    assert response.requires_doctor_review is True
    assert response.observed_symptoms == ["headache"]


def test_synthetic_summary_rejects_invalid_llm_output(monkeypatch):
    monkeypatch.setattr(
        clinical_intelligence,
        "enforce_user_rate_limit",
        lambda *args, **kwargs: None,
    )
    class _FakeClient:
        def is_configured(self):
            return True

        async def generate_structured_json(self, **kwargs):
            return {"summary": 42}

    monkeypatch.setattr(clinical_intelligence, "llm_client", _FakeClient())
    with pytest.raises(HTTPException) as error:
        asyncio.run(
            clinical_intelligence.generate_synthetic_summary(
                clinical_intelligence.SyntheticSummaryRequest(
                    statement="Synthetic headache example.",
                    synthetic_data_confirmed=True,
                ),
                SimpleNamespace(id="doctor-test", role="doctor"),
            )
        )

    assert error.value.status_code == 502
