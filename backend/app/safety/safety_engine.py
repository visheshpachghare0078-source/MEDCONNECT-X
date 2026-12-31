"""Healthcare safety verification engine (Hybrid LLM + Deterministic Rules)."""

from __future__ import annotations

import json
import logging
from typing import Any

from pydantic import BaseModel

logger = logging.getLogger(__name__)


class SafetyCheckResult(BaseModel):
    is_safe: bool
    alerts: list[dict[str, Any]]


class HealthcareSafetyEngine:
    """Clinical safety rules + optional hybrid LLM check for interactions & allergies.

    Always runs deterministic local rules first. When an LLM client is configured,
    `check_medications_hybrid` additionally checks medications and allergies outside
    the predefined table as decision support only (never replacing a clinician).
    """

    # Physiological normal ranges for adults
    VITAL_REFERENCE_RANGES = {
        "heart_rate": {"min": 50.0, "max": 100.0, "unit": "bpm", "name": "Heart Rate"},
        "bp_systolic": {"min": 90.0, "max": 140.0, "unit": "mmHg", "name": "Systolic Blood Pressure"},
        "bp_diastolic": {"min": 60.0, "max": 90.0, "unit": "mmHg", "name": "Diastolic Blood Pressure"},
        "sp_o2": {"min": 94.0, "max": 100.0, "unit": "%", "name": "Oxygen Saturation (SpO2)"},
        "temperature": {"min": 97.0, "max": 99.5, "unit": "°F", "name": "Body Temperature"},
        "blood_glucose": {"min": 70.0, "max": 140.0, "unit": "mg/dL", "name": "Blood Glucose (Fasting/Random)"},
        "respiratory_rate": {"min": 12.0, "max": 20.0, "unit": "breaths/min", "name": "Respiratory Rate"},
    }

    # Common brand names mapped to generic equivalents (lowercase)
    BRAND_TO_GENERIC: dict[str, str] = {
        "ecosprin": "aspirin",
        "disprin": "aspirin",
        "bayer": "aspirin",
        "brufen": "ibuprofen",
        "advil": "ibuprofen",
        "motrin": "ibuprofen",
        "combiflam": "ibuprofen",
        "crocin": "paracetamol",
        "dolo": "paracetamol",
        "tylenol": "acetaminophen",
        "augmentin": "amoxicillin",
        "mox": "amoxicillin",
        "amoxil": "amoxicillin",
        "glucophage": "metformin",
        "viagra": "sildenafil",
        "bactrim": "sulfamethoxazole",
        "septra": "sulfamethoxazole",
        "voveran": "diclofenac",
        "aleve": "naproxen",
        "coumadin": "warfarin",
        "lipitor": "atorvastatin",
        "zocor": "simvastatin",
        "zoloft": "sertraline",
        "prozac": "fluoxetine",
        "ultracet": "tramadol",
        "aldactone": "spironolactone",
        "cipro": "ciprofloxacin",
        "ciplox": "ciprofloxacin",
        "zithromax": "azithromycin",
        "azee": "azithromycin",
    }

    # Documented high-risk drug-drug interaction pairs
    KNOWN_DRUG_INTERACTIONS: dict[tuple[str, str], dict[str, str]] = {
        ("warfarin", "aspirin"): {
            "severity": "urgent",
            "title": "Severe Bleeding Risk",
            "description": "Concurrent use of Warfarin and Aspirin elevates major hemorrhage and gastrointestinal bleeding risks.",
        },
        ("warfarin", "ibuprofen"): {
            "severity": "urgent",
            "title": "Severe Bleeding Risk",
            "description": "NSAIDs like Ibuprofen combined with Warfarin markedly increase stomach and internal bleeding risk.",
        },
        ("warfarin", "naproxen"): {
            "severity": "urgent",
            "title": "Severe Bleeding Risk",
            "description": "NSAIDs like Naproxen combined with Warfarin markedly increase bleeding risk.",
        },
        ("warfarin", "amiodarone"): {
            "severity": "urgent",
            "title": "Excessive Anticoagulation Risk",
            "description": "Amiodarone slows Warfarin breakdown, raising bleeding risk and requiring close INR monitoring.",
        },
        ("lisinopril", "potassium"): {
            "severity": "warning",
            "title": "Hyperkalemia Hazard",
            "description": "ACE inhibitors combined with potassium supplementation can elevate blood potassium dangerously.",
        },
        ("spironolactone", "potassium"): {
            "severity": "warning",
            "title": "Hyperkalemia Hazard",
            "description": "Potassium-sparing diuretics with potassium supplements increase risk of high potassium levels.",
        },
        ("lisinopril", "ibuprofen"): {
            "severity": "warning",
            "title": "Kidney Stress & Reduced BP Effect",
            "description": "Combining ACE inhibitors with NSAIDs may strain the kidneys and blunt blood-pressure control.",
        },
        ("metformin", "contrast dye"): {
            "severity": "urgent",
            "title": "Lactic Acidosis Risk",
            "description": "Iodinated radiocontrast agents with Metformin increase acute kidney injury and lactic acidosis risks.",
        },
        ("sildenafil", "nitroglycerin"): {
            "severity": "urgent",
            "title": "Fatal Hypotension Warning",
            "description": "Co-administration of PDE5 inhibitors and nitrates can cause dangerous drops in blood pressure.",
        },
        ("ciprofloxacin", "theophylline"): {
            "severity": "warning",
            "title": "Theophylline Toxicity",
            "description": "Ciprofloxacin slows theophylline clearance, risking seizures and cardiac arrhythmias.",
        },
        ("sertraline", "tramadol"): {
            "severity": "urgent",
            "title": "Serotonin Syndrome Risk",
            "description": "Combining SSRIs like Sertraline with Tramadol increases risk of serotonin syndrome and seizures.",
        },
        ("fluoxetine", "tramadol"): {
            "severity": "urgent",
            "title": "Serotonin Syndrome Risk",
            "description": "Combining Fluoxetine with Tramadol increases risk of serotonin syndrome and seizures.",
        },
        ("clarithromycin", "simvastatin"): {
            "severity": "urgent",
            "title": "Muscle Toxicity Risk (Rhabdomyolysis)",
            "description": "Clarithromycin strongly raises Simvastatin levels, risking severe muscle breakdown.",
        },
        ("digoxin", "amiodarone"): {
            "severity": "warning",
            "title": "Digoxin Toxicity Risk",
            "description": "Amiodarone increases Digoxin levels in the blood; clinician monitoring is required.",
        },
        ("aspirin", "ibuprofen"): {
            "severity": "warning",
            "title": "GI Bleeding & Reduced Heart Protection",
            "description": "Taking Ibuprofen with Aspirin raises stomach bleeding risk and may blunt Aspirin's heart-protective effect.",
        },
    }

    ALLERGY_FAMILIES: dict[str, list[str]] = {
        "penicillin": ["amoxicillin", "ampicillin", "augmentin", "penicillin", "piperacillin"],
        "sulfa": ["bactrim", "sulfamethoxazole", "septra", "sulfasalazine"],
        "nsaid": ["aspirin", "ibuprofen", "naproxen", "diclofenac", "ketorolac"],
        "cephalosporin": ["cephalexin", "ceftriaxone", "cefuroxime", "cefixime", "cephalosporin"],
        "fluoroquinolone": ["ciprofloxacin", "levofloxacin", "moxifloxacin", "ofloxacin"],
        "macrolide": ["azithromycin", "clarithromycin", "erythromycin"],
        "opioid": ["tramadol", "morphine", "codeine", "oxycodone", "hydrocodone"],
        "ace_inhibitor": ["lisinopril", "enalapril", "ramipril", "captopril"],
    }

    @classmethod
    def normalize_drug_name(cls, name: str) -> str:
        """Normalize brand names and casing to improve matching accuracy."""
        cleaned = name.lower().strip()
        if not cleaned:
            return ""
        for brand, generic in cls.BRAND_TO_GENERIC.items():
            if brand in cleaned:
                return f"{cleaned} {generic}"
        return cleaned

    @classmethod
    def evaluate_vital(cls, vital_type: str, value: float) -> dict[str, Any] | None:
        """Validate a single vital reading against physiological boundaries."""
        ref = cls.VITAL_REFERENCE_RANGES.get(vital_type)
        if not ref:
            return None

        if value < ref["min"]:
            severity = "urgent" if (vital_type == "sp_o2" and value < 90) or (vital_type == "heart_rate" and value < 40) else "warning"
            return {
                "alert_type": "vital_range",
                "severity": severity,
                "title": f"Low {ref['name']}",
                "description": f"Recorded value {value} {ref['unit']} is below normal threshold ({ref['min']} {ref['unit']}).",
                "vital_type": vital_type,
                "value": value,
                "ref_min": ref["min"],
                "ref_max": ref["max"],
            }
        elif value > ref["max"]:
            severity = "urgent" if (vital_type == "bp_systolic" and value >= 180) or (vital_type == "heart_rate" and value >= 130) else "warning"
            return {
                "alert_type": "vital_range",
                "severity": severity,
                "title": f"High {ref['name']}",
                "description": f"Recorded value {value} {ref['unit']} exceeds normal threshold ({ref['max']} {ref['unit']}).",
                "vital_type": vital_type,
                "value": value,
                "ref_min": ref["min"],
                "ref_max": ref["max"],
            }
        return None

    @classmethod
    def check_medication_interactions(cls, medication_names: list[str]) -> list[dict[str, Any]]:
        """Cross-check a patient's active medication list for known hazardous collisions."""
        normalized = [cls.normalize_drug_name(m) for m in medication_names]
        alerts: list[dict[str, Any]] = []
        seen: set[tuple[str, str, str]] = set()

        for i in range(len(normalized)):
            if not normalized[i]:
                continue
            for j in range(i + 1, len(normalized)):
                if not normalized[j]:
                    continue
                med1, med2 = normalized[i], normalized[j]
                for (drug_a, drug_b), details in cls.KNOWN_DRUG_INTERACTIONS.items():
                    if (drug_a in med1 and drug_b in med2) or (drug_b in med1 and drug_a in med2):
                        key = (
                            min(medication_names[i].lower().strip(), medication_names[j].lower().strip()),
                            max(medication_names[i].lower().strip(), medication_names[j].lower().strip()),
                            details["title"].lower(),
                        )
                        if key in seen:
                            continue
                        seen.add(key)
                        alerts.append({
                            "alert_type": "drug_interaction",
                            "severity": details["severity"],
                            "title": details["title"],
                            "description": details["description"],
                            "involved_drugs": [medication_names[i], medication_names[j]],
                            "source": "local_rules",
                        })
        return alerts

    @classmethod
    def check_allergies(cls, prescribed_medication: str, patient_allergies: list[str]) -> list[dict[str, Any]]:
        """Verify a medication against known patient allergy profiles."""
        med_lower = cls.normalize_drug_name(prescribed_medication)
        if not med_lower:
            return []
        alerts: list[dict[str, Any]] = []
        seen: set[str] = set()

        for allergy in patient_allergies:
            allergy_clean = allergy.lower().strip()
            if not allergy_clean:
                continue
            # Direct match
            if allergy_clean in med_lower or med_lower in allergy_clean:
                dedupe_key = f"direct:{allergy_clean}:{prescribed_medication.lower().strip()}"
                if dedupe_key not in seen:
                    seen.add(dedupe_key)
                    alerts.append({
                        "alert_type": "allergy_conflict",
                        "severity": "urgent",
                        "title": f"Direct Allergy Conflict: {allergy}",
                        "medication": prescribed_medication,
                        "allergy": allergy,
                        "description": f"Patient has documented allergy to '{allergy}', which matches '{prescribed_medication}'.",
                        "source": "local_rules",
                    })
                continue

            # Class-level cross-reactivity match
            for family, members in cls.ALLERGY_FAMILIES.items():
                if allergy_clean in family or any(m in allergy_clean for m in members):
                    if any(m in med_lower for m in members):
                        dedupe_key = f"class:{family}:{prescribed_medication.lower().strip()}"
                        if dedupe_key not in seen:
                            seen.add(dedupe_key)
                            alerts.append({
                                "alert_type": "allergy_conflict",
                                "severity": "urgent",
                                "title": f"Cross-Reactive Allergy: {family.replace('_', ' ').upper()} Class",
                                "medication": prescribed_medication,
                                "allergy": allergy,
                                "description": f"Patient has a documented {family.replace('_', ' ')} allergy. '{prescribed_medication}' belongs to this drug class.",
                                "source": "local_rules",
                            })
        return alerts

    @classmethod
    async def check_medications_hybrid(
        cls,
        medications: list[str],
        patient_allergies: list[str],
        *,
        llm_client: Any = None,
    ) -> dict[str, Any]:
        """Run deterministic rules first, then augment with LLM for unseen drugs/allergies."""
        clean_meds = [m.strip() for m in medications if m and m.strip()]
        clean_allergies = [a.strip() for a in patient_allergies if a and a.strip()]

        interactions = cls.check_medication_interactions(clean_meds)
        allergy_conflicts: list[dict[str, Any]] = []
        for med in clean_meds:
            allergy_conflicts.extend(cls.check_allergies(med, clean_allergies))

        check_method = "local_rules"
        if llm_client is not None and llm_client.is_configured() and clean_meds:
            system_prompt = (
                "You are a medication safety screening assistant for MEDCONNECT-X. "
                "Check the provided medication list and documented patient allergies for "
                "well-established drug-drug interactions and allergy cross-reactivities — "
                "including brand names, generic equivalents, and drugs not in common shortlists. "
                "Report ONLY well-established clinical risks; do not invent rare speculative warnings. "
                "Never prescribe, never recommend dosages, and never declare a combination 100% safe. "
                "Return valid JSON matching the schema."
            )
            schema = {
                "type": "object",
                "properties": {
                    "drug_interactions": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "severity": {"type": "string", "enum": ["urgent", "warning", "info"]},
                                "title": {"type": "string"},
                                "description": {"type": "string"},
                                "involved_drugs": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                },
                            },
                            "required": ["severity", "title", "description", "involved_drugs"],
                        },
                    },
                    "allergy_conflicts": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "severity": {"type": "string", "enum": ["urgent", "warning"]},
                                "title": {"type": "string"},
                                "medication": {"type": "string"},
                                "allergy": {"type": "string"},
                                "description": {"type": "string"},
                            },
                            "required": ["severity", "title", "medication", "allergy", "description"],
                        },
                    },
                },
                "required": ["drug_interactions", "allergy_conflicts"],
            }
            try:
                data = await llm_client.generate_structured_json(
                    system_prompt=system_prompt,
                    user_prompt=json.dumps(
                        {"medications": clean_meds, "patient_allergies": clean_allergies},
                        ensure_ascii=False,
                    ),
                    schema=schema,
                )
                if isinstance(data, dict) and data:
                    check_method = "hybrid_llm"
                    existing_pairs = {
                        frozenset(d.lower().strip() for d in item.get("involved_drugs", []))
                        for item in interactions
                    }
                    for item in data.get("drug_interactions") or []:
                        if not isinstance(item, dict):
                            continue
                        drugs = [str(d).strip() for d in (item.get("involved_drugs") or []) if str(d).strip()]
                        pair_key = frozenset(d.lower() for d in drugs)
                        if not drugs or pair_key in existing_pairs:
                            continue
                        sev = str(item.get("severity") or "warning").lower()
                        if sev not in {"urgent", "warning", "info"}:
                            sev = "warning"
                        interactions.append({
                            "alert_type": "drug_interaction",
                            "severity": sev,
                            "title": str(item.get("title") or "Potential Drug Interaction").strip()[:160],
                            "description": str(item.get("description") or "").strip()[:500],
                            "involved_drugs": drugs[:4],
                            "source": "configured_llm",
                        })
                        existing_pairs.add(pair_key)

                    existing_allergies = {
                        (
                            str(a.get("medication", "")).lower().strip(),
                            str(a.get("allergy", "")).lower().strip(),
                        )
                        for a in allergy_conflicts
                    }
                    for item in data.get("allergy_conflicts") or []:
                        if not isinstance(item, dict):
                            continue
                        med = str(item.get("medication") or "").strip()
                        allergy = str(item.get("allergy") or "").strip()
                        if not med or not allergy:
                            continue
                        key = (med.lower(), allergy.lower())
                        if key in existing_allergies:
                            continue
                        sev = str(item.get("severity") or "urgent").lower()
                        if sev not in {"urgent", "warning"}:
                            sev = "urgent"
                        allergy_conflicts.append({
                            "alert_type": "allergy_conflict",
                            "severity": sev,
                            "title": str(item.get("title") or f"Allergy Conflict: {allergy}").strip()[:160],
                            "medication": med[:120],
                            "allergy": allergy[:120],
                            "description": str(item.get("description") or "").strip()[:500],
                            "source": "configured_llm",
                        })
                        existing_allergies.add(key)
            except Exception:
                logger.warning("LLM medication safety check unavailable; returning local rules only.")

        is_safe = len(interactions) == 0 and len(allergy_conflicts) == 0
        return {
            "is_safe": is_safe,
            "check_method": check_method,
            "drug_interactions": interactions,
            "allergy_conflicts": allergy_conflicts,
            "requires_prescriber_acknowledgement": not is_safe,
            "disclaimer": (
                "Decision support only. No conflict flagged does not guarantee safety. "
                "Always verify prescriptions and allergies with a qualified doctor or pharmacist."
            ),
        }
