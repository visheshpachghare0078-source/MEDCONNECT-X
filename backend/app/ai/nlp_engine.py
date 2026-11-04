"""Multi-language clinical entity and symptom extraction engine."""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field


class ExtractedSymptom(BaseModel):
    name: str
    severity: str = "unspecified"  # mild, moderate, severe, unspecified
    duration: str | None = None
    body_part: str | None = None


class StructuredIntakeResult(BaseModel):
    chief_complaint: str
    detected_language: str = "en"
    symptoms: list[ExtractedSymptom] = Field(default_factory=list)
    duration_overall: str | None = None
    allergies_mentioned: list[str] = Field(default_factory=list)
    current_medications_mentioned: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    raw_statement: str


class NLPEngine:
    """Clinical NLP processor handling English, Hindi, and Marathi inputs."""

    # Symptom dictionaries across English, Hindi (transliterated & Devanagari), and Marathi
    SYMPTOM_LEXICON: dict[str, list[str]] = {
        "Headache": [
            "headache", "head ache", "head pain", "migraine",
            "sir dard", "sar dard", "sar me dard", "sir me dard", "सर दर्द", "डोकेदुखी", "डोक्यात कळ"
        ],
        "Fever": [
            "fever", "pyrexia", "high temp", "chills",
            "b बुखार", "bukhar", "tap", "ताप", "garam sharir", "ang dukhi"
        ],
        "Cough": [
            "cough", "coughing", "dry cough", "wet cough",
            "khasi", "khaansi", "khokla", "खोखला", "खोकला", "कफ"
        ],
        "Chest Pain": [
            "chest pain", "chest tightness", "chest pressure",
            "chaati me dard", "seene me dard", "छातीत दुखणे", "छाती में दर्द"
        ],
        "Shortness of Breath": [
            "shortness of breath", "breathlessness", "difficulty breathing", "dyspnea",
            "saas lene me takleef", "dum ghutna", "श्वास घेण्यास त्रास", "सांस फूलना"
        ],
        "Abdominal Pain": [
            "stomach pain", "abdominal pain", "belly ache", "stomach cramp",
            "pet dard", "pet me dard", "पोटदुखी", "पोटात दुखणे", "पेट दर्द"
        ],
        "Fatigue": [
            "fatigue", "tiredness", "exhaustion", "weakness",
            "kamzori", "thakan", "thakavat", "थकवा", "कमजोरी"
        ],
        "Nausea / Vomiting": [
            "nausea", "vomiting", "throwing up",
            "ulti", "jee machlana", "मळमळ", "उलटी"
        ],
        "Dizziness": [
            "dizziness", "lightheadedness", "vertigo",
            "chakkar", "chakkar aana", "चक्कर येणे"
        ],
        "Joint Pain": [
            "joint pain", "knee pain", "arthritis",
            "jodo me dard", "ghutno me dard", "सांधेदुखी", "गुडघेदुखी"
        ]
    }

    SEVERITY_KEYWORDS: dict[str, list[str]] = {
        "mild": ["mild", "slight", "little", "halka", "thoda", "हल्का", "किंचित", "कमी"],
        "moderate": ["moderate", "medium", "theek theek", "मध्यम"],
        "severe": ["severe", "extreme", "unbearable", "intense", "bahut zyada", "tez", "तीव्र", "खूप जास्त", "असह्य"]
    }

    DURATION_PATTERNS = [
        re.compile(r"(\d+)\s*(days?|din|divas|दिवस|दिन)", re.IGNORECASE),
        re.compile(r"(\d+)\s*(weeks?|hafte|hapte|आठवडे|हफ्ते)", re.IGNORECASE),
        re.compile(r"(\d+)\s*(months?|mahine|महिने)", re.IGNORECASE),
        re.compile(r"since\s*(yesterday|last night|kal|kal se|कालपासून)", re.IGNORECASE),
        re.compile(r"(today|aaj|आजपासून)", re.IGNORECASE),
    ]
    ALLERGY_PATTERN = re.compile(
        r"(?:allerg(?:y|ies)|allergic to|एलर्जी)\s*(?:to|से|से है|आहे)?\s*"
        r"([a-zA-Z][a-zA-Z0-9 -]{1,60}|[\u0900-\u097f]{2,30})",
        re.IGNORECASE,
    )
    MEDICATION_PATTERN = re.compile(
        r"(?:taking|takes|on|medication(?:s)?|दवा|औषध(?:े)?|गोळ्या?)\s*"
        r"(?::|है|आहे|की)?\s*([a-zA-Z][a-zA-Z0-9 -]{1,60}|[\u0900-\u097f]{2,30})",
        re.IGNORECASE,
    )

    @classmethod
    def detect_language(cls, text: str) -> str:
        """Heuristic script and keyword detection for EN, HI, MR."""
        # Check Devanagari Unicode block (U+0900 to U+097F)
        if any("\u0900" <= char <= "\u097f" for char in text):
            # Check for distinctive Marathi words
            marathi_markers = ["आहे", "होते", "त्रास", "दुखणे", "कालपासून", "खूप", "सांधे"]
            if any(marker in text for marker in marathi_markers):
                return "mr"
            return "hi"
        return "en"

    @classmethod
    def extract_structured_intake(cls, statement: str) -> StructuredIntakeResult:
        """Parse natural language clinical intake into validated clinical structure."""
        lang = cls.detect_language(statement)
        lowered = statement.casefold()

        # 1. Identify Duration
        detected_duration: str | None = None
        for pattern in cls.DURATION_PATTERNS:
            match = pattern.search(lowered)
            if match:
                detected_duration = match.group(0).strip()
                break

        # 2. Identify Severity
        detected_severity = "unspecified"
        for severity, keywords in cls.SEVERITY_KEYWORDS.items():
            if any(re.search(rf"\b{re.escape(kw)}\b", lowered) for kw in keywords):
                detected_severity = severity
                break

        # 3. Extract Symptoms
        symptoms: list[ExtractedSymptom] = []
        for standard_name, aliases in cls.SYMPTOM_LEXICON.items():
            for alias in aliases:
                # Match either as whole word or unicode phrase
                if re.search(rf"(^|\s|[,.]){re.escape(alias.casefold())}($|\s|[,.])", lowered):
                    symptoms.append(
                        ExtractedSymptom(
                            name=standard_name,
                            severity=detected_severity,
                            duration=detected_duration,
                        )
                    )
                    break

        # 4. Formulate Chief Complaint
        if symptoms:
            chief_complaint = ", ".join(s.name for s in symptoms)
            if detected_duration:
                chief_complaint += f" for {detected_duration}"
        else:
            # Fallback to truncated raw statement
            chief_complaint = (statement[:80] + "...") if len(statement) > 80 else statement

        # 5. Extract explicitly named allergies and medications.
        allergies_mentioned = cls._extract_named_values(cls.ALLERGY_PATTERN, statement)
        medications_mentioned = cls._extract_named_values(cls.MEDICATION_PATTERN, statement)

        # 6. Missing Information Flags
        missing: list[str] = []
        if not detected_duration:
            missing.append("Symptom duration is not specified.")
        if detected_severity == "unspecified":
            missing.append("Symptom severity (mild/moderate/severe) is not specified.")
        if not allergies_mentioned:
            missing.append("Allergy status is not recorded.")

        return StructuredIntakeResult(
            chief_complaint=chief_complaint,
            detected_language=lang,
            symptoms=symptoms,
            duration_overall=detected_duration,
            allergies_mentioned=allergies_mentioned,
            current_medications_mentioned=medications_mentioned,
            missing_information=missing,
            raw_statement=statement,
        )

    @staticmethod
    def _extract_named_values(pattern: re.Pattern[str], text: str) -> list[str]:
        values: list[str] = []
        for match in pattern.finditer(text):
            value = re.sub(r"\s+", " ", match.group(1)).strip(" .,;:")
            if value and value.casefold() not in {item.casefold() for item in values}:
                values.append(value)
        return values
