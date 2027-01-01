"""Multi-language clinical entity and symptom extraction engine (Hybrid LLM + Rules)."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class ExtractedSymptom(BaseModel):
    name: str
    severity: str = "unspecified"  # mild, moderate, severe, unspecified
    duration: str | None = None
    body_part: str | None = None


class StructuredIntakeResult(BaseModel):
    chief_complaint: str
    detected_language: str = "en"
    symptoms: list[ExtractedSymptom] = Field(default_factory=list)
    negated_symptoms: list[str] = Field(default_factory=list)
    duration_overall: str | None = None
    allergies_mentioned: list[str] = Field(default_factory=list)
    current_medications_mentioned: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    extraction_method: str = "local_rules"  # configured_llm | local_rules
    raw_statement: str


class NLPEngine:
    """Clinical NLP processor supporting English, Hindi, and Marathi inputs.

    When an LLM client is configured, `extract_structured_intake_hybrid` handles
    arbitrary open-ended complaints outside the predefined lexicon. It always
    falls back cleanly to the deterministic local rules engine on failure or
    when no API key is configured.
    """

    # Symptom dictionaries across English, Hindi (transliterated & Devanagari), and Marathi
    SYMPTOM_LEXICON: dict[str, list[str]] = {
        "Headache": [
            "headache", "head ache", "head pain", "migraine",
            "sir dard", "sar dard", "sar me dard", "sir me dard", "सर दर्द", "डोकेदुखी", "डोक्यात कळ",
        ],
        "Fever": [
            "fever", "pyrexia", "high temp", "high temperature", "chills",
            "बुखार", "bukhar", "tap", "ताप", "garam sharir",
        ],
        "Cough": [
            "cough", "coughing", "dry cough", "wet cough",
            "khasi", "khaansi", "khokla", "खोखला", "खोकला", "कफ", "खांसी",
        ],
        "Chest Pain": [
            "chest pain", "chest tightness", "chest pressure",
            "chaati me dard", "seene me dard", "छातीत दुखणे", "छाती में दर्द",
        ],
        "Shortness of Breath": [
            "shortness of breath", "breathlessness", "difficulty breathing", "dyspnea",
            "can't breathe", "cannot breathe", "trouble breathing",
            "saas lene me takleef", "dum ghutna", "श्वास घेण्यास त्रास", "सांस फूलना",
        ],
        "Abdominal Pain": [
            "stomach pain", "abdominal pain", "belly ache", "stomach cramp", "stomach ache",
            "pet dard", "pet me dard", "पोटदुखी", "पोटात दुखणे", "पेट दर्द",
        ],
        "Fatigue": [
            "fatigue", "tiredness", "exhaustion", "weakness", "feeling tired",
            "kamzori", "thakan", "thakavat", "थकवा", "कमजोरी",
        ],
        "Nausea / Vomiting": [
            "nausea", "vomiting", "throwing up",
            "ulti", "jee machlana", "मळमळ", "उलटी", "उल्टी",
        ],
        "Dizziness": [
            "dizziness", "dizzy", "lightheadedness", "vertigo",
            "chakkar", "chakkar aana", "चक्कर येणे", "चक्कर",
        ],
        "Joint Pain": [
            "joint pain", "knee pain", "arthritis",
            "jodo me dard", "ghutno me dard", "सांधेदुखी", "गुडघेदुखी",
        ],
        "Sore Throat": [
            "sore throat", "throat pain", "gale me dard", "गले में दर्द", "घसा दुखणे",
        ],
        "Body Ache": [
            "body ache", "body pain", "muscle pain", "ang dukhi", "badan dard",
            "बदन दर्द", "अंगदुखी",
        ],
        "Cold / Runny Nose": [
            "runny nose", "common cold", "nasal congestion", "blocked nose",
            "zukham", "sardi", "जुकाम", "सर्दी", "नाक वाहणे",
        ],
        "Diarrhea": [
            "diarrhea", "loose motions", "loose motion", "dast", "दस्त", "जुलाब",
        ],
        "Skin Rash": [
            "skin rash", "rash", "hives", "itching", "itchy skin", "khujli", "खुजली", "पुरळ",
        ],
        "Back Pain": [
            "back pain", "lower back pain", "kamar dard", "कमर दर्द", "पाठदुखी", "कंबरदुखी",
        ],
        "Ear Pain": [
            "ear pain", "earache", "kaan dard", "कान दर्द", "कानदुखी",
        ],
        "Eye Pain / Redness": [
            "eye pain", "blurred vision", "red eyes", "aankh dard", "आंख में दर्द", "डोळे दुखणे",
        ],
        "Burning Urination": [
            "burning urination", "painful urination", "burning while peeing", "peshab me jalan",
            "पेशाब में जलन", "लघवीला जळजळ",
        ],
        "Fainting": [
            "fainting", "fainted", "passed out", "unconscious", "behosh", "बेहोश", "बेशुद्ध",
        ],
        "Severe Bleeding": [
            "severe bleeding", "heavy bleeding", "bleeding won't stop", "zyada khoon", "अति रक्तस्त्राव",
        ],
        "Insomnia": [
            "insomnia", "cannot sleep", "trouble sleeping", "neend nahi aa rahi", "झोप न येणे",
        ],
    }

    RED_FLAG_NAMES: frozenset[str] = frozenset(
        {"Chest Pain", "Shortness of Breath", "Fainting", "Severe Bleeding"}
    )

    SEVERITY_KEYWORDS: dict[str, list[str]] = {
        "severe": [
            "severe", "extreme", "unbearable", "intense", "very bad",
            "bahut zyada", "tez", "तेज", "तेज़", "तीव्र", "खूप जास्त", "असह्य", "बहुत ज्यादा",
        ],
        "moderate": ["moderate", "medium", "theek theek", "मध्यम"],
        "mild": ["mild", "slight", "little", "halka", "thoda", "हल्का", "किंचित", "कमी"],
    }

    NEGATION_MARKERS: tuple[str, ...] = (
        "no ", "not ", "without ", "denies ", "denied ", "never ", "zero ",
        "don't have ", "do not have ", "nahi ", "nahin ", "नहीं ", "नाही ", "ना ",
    )

    DURATION_PATTERNS = [
        re.compile(
            r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*(hours?|hrs?|ghante|तास)",
            re.IGNORECASE,
        ),
        re.compile(
            r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*(days?|din|divas|दिवस|दिन)",
            re.IGNORECASE,
        ),
        re.compile(
            r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*(weeks?|hafte|hapte|आठवडे|हफ्ते)",
            re.IGNORECASE,
        ),
        re.compile(
            r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*(months?|mahine|महिने)",
            re.IGNORECASE,
        ),
        re.compile(
            r"since\s*(yesterday|last night|morning|evening|kal|kal se|subah|कालपासून)",
            re.IGNORECASE,
        ),
        re.compile(r"(today|aaj|आजपासून|कल से|आज)", re.IGNORECASE),
    ]

    ALLERGY_PATTERN = re.compile(
        r"(?:allerg(?:y|ies)|allergic(?:\s+to)?|एलर्जी|अ‍ॅलर्जी|ॲलर्जी)\s*"
        r"(?:to|:|से|से है|आहे)?\s*"
        r"([a-zA-Z][a-zA-Z0-9 -]{1,50}|[\u0900-\u097f]{2,30})",
        re.IGNORECASE,
    )
    MEDICATION_PATTERN = re.compile(
        r"(?:taking|takes|currently on|on medication(?:s)?|medications?\s*:|medicine(?:s)?\s*:|दवा|औषध(?:े)?|गोळ्या?)\s*"
        r"(?::|है|आहे|की)?\s*([a-zA-Z][a-zA-Z0-9 -]{1,50}|[\u0900-\u097f]{2,30})",
        re.IGNORECASE,
    )

    @classmethod
    def detect_language(cls, text: str) -> str:
        """Heuristic script and keyword detection for EN, HI, MR."""
        if any("\u0900" <= char <= "\u097f" for char in text):
            marathi_markers = ["आहे", "होते", "त्रास", "दुखणे", "कालपासून", "खूप", "सांधे", "नाही", "मला"]
            if any(marker in text for marker in marathi_markers):
                return "mr"
            return "hi"
        return "en"

    @staticmethod
    def _term_positions(text: str, term: str) -> list[int]:
        """Return match start positions using Unicode-safe boundary checks."""
        positions: list[int] = []
        needle = term.casefold()
        start = 0
        while True:
            idx = text.find(needle, start)
            if idx == -1:
                break
            end = idx + len(needle)
            left_ok = idx == 0 or not text[idx - 1].isalpha()
            right_ok = end == len(text) or not text[end].isalpha()
            if left_ok and right_ok:
                positions.append(idx)
            start = idx + 1
        return positions

    POST_NEGATION_MARKERS: tuple[str, ...] = (
        "नहीं", "नाही", "nahi", "nahin", "ना ", "no ",
    )

    @classmethod
    def _is_negated(cls, lowered: str, pos: int, term_len: int = 0) -> bool:
        """Check whether a negation cue appears shortly before (EN) or after (HI/MR) the term."""
        before = lowered[max(0, pos - 28) : pos]
        if re.search(r"[,.;!?]", before):
            before = re.split(r"[,.;!?]", before)[-1]
        if any(before.endswith(marker) or f" {marker}" in f" {before}" for marker in cls.NEGATION_MARKERS):
            return True
        after_start = pos + term_len
        after = lowered[after_start : after_start + 18]
        if re.search(r"[,.;!?]", after):
            after = re.split(r"[,.;!?]", after)[0]
        return any(
            re.search(rf"^\s+{re.escape(marker.strip())}(?:\s|$)", after)
            for marker in cls.POST_NEGATION_MARKERS
        )

    @classmethod
    def extract_structured_intake(cls, statement: str) -> StructuredIntakeResult:
        """Parse patient intake using improved deterministic rules (EN/HI/MR)."""
        lang = cls.detect_language(statement)
        lowered = statement.casefold()

        # 1. Identify Duration
        detected_duration: str | None = None
        for pattern in cls.DURATION_PATTERNS:
            match = pattern.search(lowered)
            if match:
                detected_duration = match.group(0).strip()
                break

        # 2. Identify Severity (Unicode-safe matching)
        detected_severity = "unspecified"
        for severity in ("severe", "moderate", "mild"):
            if any(cls._term_positions(lowered, kw) for kw in cls.SEVERITY_KEYWORDS[severity]):
                detected_severity = severity
                break

        # 3. Extract active vs negated symptoms
        symptoms: list[ExtractedSymptom] = []
        negated_symptoms: list[str] = []
        red_flags: list[str] = []

        for standard_name, aliases in cls.SYMPTOM_LEXICON.items():
            matched_active = False
            matched_negated = False
            for alias in aliases:
                for pos in cls._term_positions(lowered, alias):
                    if cls._is_negated(lowered, pos, len(alias)):
                        matched_negated = True
                    else:
                        matched_active = True
            if matched_active:
                symptoms.append(
                    ExtractedSymptom(
                        name=standard_name,
                        severity=detected_severity,
                        duration=detected_duration,
                    )
                )
                if standard_name in cls.RED_FLAG_NAMES:
                    red_flags.append(standard_name)
            elif matched_negated:
                negated_symptoms.append(standard_name)

        # 4. Chief Complaint
        if symptoms:
            chief_complaint = ", ".join(s.name for s in symptoms)
            if detected_duration:
                chief_complaint += f" for {detected_duration}"
        else:
            chief_complaint = (statement[:80] + "...") if len(statement) > 80 else statement

        # 5. Allergies & medications (tightened patterns to avoid false positives)
        allergies_mentioned = cls._extract_named_values(cls.ALLERGY_PATTERN, statement)
        medications_mentioned = cls._extract_named_values(cls.MEDICATION_PATTERN, statement)

        # 6. Missing information & follow-up questions
        missing, follow_ups = cls._build_missing_and_followups(
            detected_duration=detected_duration,
            detected_severity=detected_severity,
            allergies_mentioned=allergies_mentioned,
            medications_mentioned=medications_mentioned,
        )

        return StructuredIntakeResult(
            chief_complaint=chief_complaint,
            detected_language=lang,
            symptoms=symptoms,
            negated_symptoms=negated_symptoms,
            duration_overall=detected_duration,
            allergies_mentioned=allergies_mentioned,
            current_medications_mentioned=medications_mentioned,
            red_flags=red_flags,
            missing_information=missing,
            follow_up_questions=follow_ups,
            extraction_method="local_rules",
            raw_statement=statement,
        )

    @classmethod
    async def extract_structured_intake_hybrid(
        cls,
        statement: str,
        *,
        llm_client: Any = None,
    ) -> StructuredIntakeResult:
        """Use configured LLM for arbitrary open-ended text; fall back cleanly to rules."""
        fallback = cls.extract_structured_intake(statement)
        if llm_client is None or not llm_client.is_configured():
            return fallback

        system_prompt = (
            "You are a structured medical intake extractor for MEDCONNECT-X. "
            "Extract ONLY information explicitly stated by the patient in English, Hindi, or Marathi. "
            "Handle ANY symptom, body area, duration, severity, allergy, or medication — not just common terms. "
            "Never diagnose a disease, never guess missing facts, and never recommend medicines or dosages. "
            "If the patient writes in Hindi or Marathi (detected_language is 'hi' or 'mr'), keep the original "
            "phrase AND add a concise English translation in parentheses for EVERY extracted text field so "
            "doctors who do not read that language can understand it — for example: "
            "chief_complaint: 'तीव्र डोकेदुखी, हलका ताप (Severe headache, mild fever)', "
            "name: 'डोकेदुखी (Headache)', body_part: 'डोके (Head)', "
            "negated_symptoms: ['छातीत दुखणे (Chest pain)']. "
            "If the patient writes in English ('en'), output clean English only without duplicate parentheses. "
            "Put denied symptoms (e.g. 'no fever', 'without chest pain', 'ताप नाही') in negated_symptoms, "
            "NOT in symptoms. Put urgent warning signs (chest pain, difficulty breathing, severe bleeding, "
            "fainting, stroke symptoms, sudden confusion) in red_flags ONLY if actively reported. "
            "Return valid JSON matching the exact schema."
        )
        schema = {
            "type": "object",
            "properties": {
                "chief_complaint": {"type": "string"},
                "detected_language": {"type": "string", "enum": ["en", "hi", "mr"]},
                "symptoms": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "severity": {
                                "type": "string",
                                "enum": ["mild", "moderate", "severe", "unspecified"],
                            },
                            "duration": {"type": ["string", "null"]},
                            "body_part": {"type": ["string", "null"]},
                        },
                        "required": ["name", "severity"],
                    },
                },
                "negated_symptoms": {"type": "array", "items": {"type": "string"}},
                "duration_overall": {"type": ["string", "null"]},
                "allergies_mentioned": {"type": "array", "items": {"type": "string"}},
                "current_medications_mentioned": {"type": "array", "items": {"type": "string"}},
                "red_flags": {"type": "array", "items": {"type": "string"}},
                "missing_information": {"type": "array", "items": {"type": "string"}},
                "follow_up_questions": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["chief_complaint", "detected_language", "symptoms"],
        }
        try:
            data = await llm_client.generate_structured_json(
                system_prompt=system_prompt,
                user_prompt=json.dumps({"patient_statement": statement.strip()}, ensure_ascii=False),
                schema=schema,
            )
            if not isinstance(data, dict) or not str(data.get("chief_complaint", "")).strip():
                return fallback

            symptoms_parsed: list[ExtractedSymptom] = []
            for raw in data.get("symptoms") or []:
                if not isinstance(raw, dict) or not str(raw.get("name", "")).strip():
                    continue
                sev = str(raw.get("severity") or "unspecified").lower()
                if sev not in {"mild", "moderate", "severe", "unspecified"}:
                    sev = "unspecified"
                symptoms_parsed.append(
                    ExtractedSymptom(
                        name=str(raw["name"]).strip()[:120],
                        severity=sev,
                        duration=(str(raw["duration"]).strip()[:80] if raw.get("duration") else None),
                        body_part=(str(raw["body_part"]).strip()[:80] if raw.get("body_part") else None),
                    )
                )

            def _clean_list(key: str) -> list[str]:
                items = data.get(key) or []
                return [str(x).strip()[:160] for x in items if str(x).strip()][:15]

            lang = str(data.get("detected_language") or fallback.detected_language)
            if lang not in {"en", "hi", "mr"}:
                lang = fallback.detected_language

            duration_overall = (
                str(data["duration_overall"]).strip()[:80]
                if data.get("duration_overall")
                else fallback.duration_overall
            )
            allergies = _clean_list("allergies_mentioned")
            medications = _clean_list("current_medications_mentioned")
            red_flags = list(dict.fromkeys(_clean_list("red_flags") + fallback.red_flags))
            missing = _clean_list("missing_information")
            follow_ups = _clean_list("follow_up_questions")
            if not missing and not follow_ups:
                missing, follow_ups = cls._build_missing_and_followups(
                    detected_duration=duration_overall,
                    detected_severity=(
                        symptoms_parsed[0].severity if symptoms_parsed else "unspecified"
                    ),
                    allergies_mentioned=allergies,
                    medications_mentioned=medications,
                )

            return StructuredIntakeResult(
                chief_complaint=str(data["chief_complaint"]).strip()[:200],
                detected_language=lang,
                symptoms=symptoms_parsed,
                negated_symptoms=_clean_list("negated_symptoms"),
                duration_overall=duration_overall,
                allergies_mentioned=allergies,
                current_medications_mentioned=medications,
                red_flags=red_flags,
                missing_information=missing,
                follow_up_questions=follow_ups,
                extraction_method="configured_llm",
                raw_statement=statement,
            )
        except Exception:
            logger.warning("LLM smart-intake unavailable; falling back to local rules.")
            return fallback

    @staticmethod
    def _build_missing_and_followups(
        *,
        detected_duration: str | None,
        detected_severity: str,
        allergies_mentioned: list[str],
        medications_mentioned: list[str],
    ) -> tuple[list[str], list[str]]:
        missing: list[str] = []
        follow_ups: list[str] = []
        if not detected_duration:
            missing.append("Symptom duration is not specified.")
            follow_ups.append("When did these symptoms start?")
        if detected_severity == "unspecified":
            missing.append("Symptom severity (mild/moderate/severe) is not specified.")
            follow_ups.append("How strong is the discomfort (mild, moderate, or severe)?")
        if not allergies_mentioned:
            missing.append("Allergy status is not recorded.")
            follow_ups.append("Do you have any known medicine or food allergies?")
        if not medications_mentioned:
            follow_ups.append("Are you currently taking any regular medicines?")
        return missing, follow_ups

    @staticmethod
    def _extract_named_values(pattern: re.Pattern[str], text: str) -> list[str]:
        values: list[str] = []
        for match in pattern.finditer(text):
            value = re.sub(r"\s+", " ", match.group(1)).strip(" .,;:")
            if value and value.casefold() not in {item.casefold() for item in values}:
                values.append(value)
        return values
