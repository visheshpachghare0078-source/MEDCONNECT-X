"""Tests for hybrid Medication Safety engine (brand normalization, rules, LLM fallback)."""

from __future__ import annotations

import asyncio

from app.safety.safety_engine import HealthcareSafetyEngine


class _FakeLLMClient:
    def __init__(self, payload: dict | None = None, *, error: Exception | None = None):
        self._payload = payload
        self._error = error

    def is_configured(self) -> bool:
        return True

    async def generate_structured_json(self, *, system_prompt: str, user_prompt: str, schema: dict):
        if self._error is not None:
            raise self._error
        return self._payload


def test_brand_name_normalization_detects_interaction() -> None:
    result = asyncio.run(
        HealthcareSafetyEngine.check_medications_hybrid(
            ["Ecosprin 75mg", "Warfarin 5mg"],
            [],
        )
    )
    assert result["is_safe"] is False
    assert result["check_method"] == "local_rules"
    assert result["requires_prescriber_acknowledgement"] is True
    assert len(result["drug_interactions"]) == 1
    assert result["drug_interactions"][0]["severity"] == "urgent"
    assert "bleeding" in result["drug_interactions"][0]["title"].lower()


def test_empty_string_allergy_does_not_flag_false_positive() -> None:
    result = asyncio.run(
        HealthcareSafetyEngine.check_medications_hybrid(
            ["Paracetamol 500mg"],
            ["", "   "],
        )
    )
    assert result["is_safe"] is True
    assert result["allergy_conflicts"] == []
    assert result["drug_interactions"] == []
    assert result["requires_prescriber_acknowledgement"] is False


def test_expanded_cross_reactivity_classes() -> None:
    ceph_result = asyncio.run(
        HealthcareSafetyEngine.check_medications_hybrid(
            ["Ceftriaxone 1g"],
            ["cephalosporin"],
        )
    )
    assert ceph_result["is_safe"] is False
    assert len(ceph_result["allergy_conflicts"]) == 1
    assert "CEPHALOSPORIN" in ceph_result["allergy_conflicts"][0]["title"]

    nsaid_result = asyncio.run(
        HealthcareSafetyEngine.check_medications_hybrid(
            ["Voveran 50mg"],
            ["NSAID"],
        )
    )
    assert nsaid_result["is_safe"] is False
    assert len(nsaid_result["allergy_conflicts"]) == 1
    assert nsaid_result["allergy_conflicts"][0]["medication"] == "Voveran 50mg"
    assert nsaid_result["allergy_conflicts"][0]["allergy"] == "NSAID"


def test_hybrid_llm_adds_unseen_risk_and_deduplicates_local_rule() -> None:
    fake_llm = _FakeLLMClient(
        {
            "drug_interactions": [
                # Duplicate of local rule (should be skipped)
                {
                    "severity": "urgent",
                    "title": "Duplicate Warfarin + Aspirin",
                    "description": "Duplicate.",
                    "involved_drugs": ["Warfarin", "Aspirin"],
                },
                # Unseen interaction outside local table (should be kept)
                {
                    "severity": "warning",
                    "title": "QT Prolongation Risk",
                    "description": "Ondansetron with Azithromycin can prolong the QT interval.",
                    "involved_drugs": ["Ondansetron", "Azithromycin"],
                },
            ],
            "allergy_conflicts": [
                {
                    "severity": "warning",
                    "title": "Sulfite Sensitivity Caution",
                    "medication": "Ondansetron",
                    "allergy": "Sulfite",
                    "description": "Certain injectable formulations contain sulfites.",
                }
            ],
        }
    )

    result = asyncio.run(
        HealthcareSafetyEngine.check_medications_hybrid(
            ["Warfarin", "Aspirin", "Ondansetron", "Azithromycin"],
            ["Sulfite"],
            llm_client=fake_llm,
        )
    )

    assert result["is_safe"] is False
    assert result["check_method"] == "hybrid_llm"
    assert len(result["drug_interactions"]) == 2
    sources = [item["source"] for item in result["drug_interactions"]]
    assert sources == ["local_rules", "configured_llm"]
    assert len(result["allergy_conflicts"]) == 1
    assert result["allergy_conflicts"][0]["source"] == "configured_llm"


def test_hybrid_llm_failure_falls_back_to_local_rules() -> None:
    failing_llm = _FakeLLMClient(error=RuntimeError("LLM timeout"))
    result = asyncio.run(
        HealthcareSafetyEngine.check_medications_hybrid(
            ["Brufen 400mg", "Warfarin 5mg"],
            [],
            llm_client=failing_llm,
        )
    )
    assert result["is_safe"] is False
    assert result["check_method"] == "local_rules"
    assert len(result["drug_interactions"]) == 1
    assert result["drug_interactions"][0]["source"] == "local_rules"
