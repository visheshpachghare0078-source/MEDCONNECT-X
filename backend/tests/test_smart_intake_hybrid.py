"""Tests for hybrid LLM + improved rules Smart Intake engine."""

from __future__ import annotations

import asyncio

from app.ai.nlp_engine import NLPEngine


def test_negation_hindi_fever_and_medication_false_positive() -> None:
    # Negated fever must NOT be extracted as active symptom; Hindi बुखार must match when active.
    negated = NLPEngine.extract_structured_intake(
        "I have a mild sore throat for two days, no fever, and pain on my left side"
    )
    active_names = {s.name for s in negated.symptoms}
    assert "Sore Throat" in active_names
    assert "Fever" not in active_names
    assert "Fever" in negated.negated_symptoms
    assert "my left side" not in negated.current_medications_mentioned
    assert negated.duration_overall == "two days"
    assert negated.extraction_method == "local_rules"

    hindi = NLPEngine.extract_structured_intake("मुझे कल से तेज बुखार है, खांसी नहीं है")
    assert hindi.detected_language == "hi"
    assert any(s.name == "Fever" and s.severity == "severe" for s in hindi.symptoms)
    assert "Cough" in hindi.negated_symptoms

    marathi = NLPEngine.extract_structured_intake("मला दोन दिवसांपासून डोकेदुखी आणि मळमळ आहे, ताप नाही")
    assert marathi.detected_language == "mr"
    assert {s.name for s in marathi.symptoms} == {"Headache", "Nausea / Vomiting"}
    assert "Fever" in marathi.negated_symptoms


def test_hybrid_llm_handles_unseen_symptoms_and_falls_back_cleanly() -> None:
    class FakeLLM:
        def is_configured(self) -> bool:
            return True

        async def generate_structured_json(self, **kwargs):
            return {
                "chief_complaint": "Ringing in right ear and tingling fingers",
                "detected_language": "en",
                "symptoms": [
                    {
                        "name": "Tinnitus (ringing in ear)",
                        "severity": "moderate",
                        "duration": "3 days",
                        "body_part": "right ear",
                    },
                    {
                        "name": "Tingling",
                        "severity": "mild",
                        "duration": "3 days",
                        "body_part": "fingers",
                    },
                ],
                "negated_symptoms": ["Fever"],
                "duration_overall": "3 days",
                "allergies_mentioned": ["Sulfa drugs"],
                "current_medications_mentioned": ["Metformin"],
                "red_flags": [],
                "missing_information": [],
                "follow_up_questions": ["Does the ringing get worse in quiet rooms?"],
            }

    res = asyncio.run(
        NLPEngine.extract_structured_intake_hybrid(
            "Ringing in right ear and mild tingling fingers for 3 days, no fever. Allergic to sulfa drugs, taking metformin.",
            llm_client=FakeLLM(),
        )
    )
    assert res.extraction_method == "configured_llm"
    assert any("Tinnitus" in s.name for s in res.symptoms)
    assert "Fever" in res.negated_symptoms
    assert "Sulfa drugs" in res.allergies_mentioned
    assert "Metformin" in res.current_medications_mentioned

    class FailingLLM:
        def is_configured(self) -> bool:
            return True

        async def generate_structured_json(self, **kwargs):
            raise RuntimeError("upstream down")

    fallback = asyncio.run(
        NLPEngine.extract_structured_intake_hybrid(
            "Severe chest pain since morning",
            llm_client=FailingLLM(),
        )
    )
    assert fallback.extraction_method == "local_rules"
    assert "Chest Pain" in fallback.red_flags
