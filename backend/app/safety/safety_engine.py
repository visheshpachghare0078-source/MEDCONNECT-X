"""Healthcare safety verification engine."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel


class SafetyCheckResult(BaseModel):
    is_safe: bool
    alerts: list[dict[str, Any]]


class HealthcareSafetyEngine:
    """Rigorous clinical safety rules for vital signs, drug interactions, and allergies."""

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

    # Documented high-risk drug-drug interaction pairs
    KNOWN_DRUG_INTERACTIONS = {
        ("warfarin", "aspirin"): {
            "severity": "urgent",
            "title": "Severe Bleeding Risk",
            "description": "Concurrent use of Warfarin and Aspirin synergistically elevates major hemorrhage and gastrointestinal bleeding risks.",
        },
        ("lisinopril", "potassium"): {
            "severity": "warning",
            "title": "Hyperkalemia Hazard",
            "description": "ACE inhibitors combined with potassium supplementation can induce severe cardiac hyperkalemia.",
        },
        ("metformin", "contrast dye"): {
            "severity": "urgent",
            "title": "Lactic Acidosis Risk",
            "description": "Iodinated radiocontrast agents with Metformin increase acute renal failure and lactic acidosis risks.",
        },
        ("sildenafil", "nitroglycerin"): {
            "severity": "urgent",
            "title": "Fatal Hypotension Warning",
            "description": "Co-administration of PDE5 inhibitors and organic nitrates causes profound, life-threatening drops in blood pressure.",
        },
        ("ciprofloxacin", "theophylline"): {
            "severity": "warning",
            "title": "Theophylline Toxicity",
            "description": "Ciprofloxacin inhibits theophylline clearance, risking seizures and cardiac arrhythmias.",
        },
    }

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
        normalized = [m.lower().strip() for m in medication_names]
        alerts: list[dict[str, Any]] = []

        for i in range(len(normalized)):
            for j in range(i + 1, len(normalized)):
                med1, med2 = normalized[i], normalized[j]
                for (drug_a, drug_b), details in cls.KNOWN_DRUG_INTERACTIONS.items():
                    if (drug_a in med1 and drug_b in med2) or (drug_b in med1 and drug_a in med2):
                        alerts.append({
                            "alert_type": "drug_interaction",
                            "severity": details["severity"],
                            "title": details["title"],
                            "description": details["description"],
                            "involved_drugs": [medication_names[i], medication_names[j]],
                        })
        return alerts

    @classmethod
    def check_allergies(cls, prescribed_medication: str, patient_allergies: list[str]) -> list[dict[str, Any]]:
        """Verify new medication against known patient allergy profiles."""
        med_lower = prescribed_medication.lower()
        alerts: list[dict[str, Any]] = []

        # Common allergy cross-reactivity families
        ALLERGY_FAMILIES = {
            "penicillin": ["amoxicillin", "ampicillin", "augmentin", "penicillin", "piperacillin"],
            "sulfa": ["bactrim", "sulfamethoxazole", "septra", "sulfasalazine"],
            "nsaid": ["aspirin", "ibuprofen", "naproxen", "diclofenac", "ketorolac"],
        }

        for allergy in patient_allergies:
            allergy_clean = allergy.lower().strip()
            # Direct match
            if allergy_clean in med_lower or med_lower in allergy_clean:
                alerts.append({
                    "alert_type": "allergy_conflict",
                    "severity": "urgent",
                    "title": f"Direct Allergy Conflict: {allergy}",
                    "description": f"Patient has documented allergy to '{allergy}', which matches prescribed medication '{prescribed_medication}'.",
                })
                continue

            # Class-level cross-reactivity match
            for family, members in ALLERGY_FAMILIES.items():
                if allergy_clean in family or any(m in allergy_clean for m in members):
                    if any(m in med_lower for m in members):
                        alerts.append({
                            "alert_type": "allergy_conflict",
                            "severity": "urgent",
                            "title": f"Cross-Reactive Allergy: {family.upper()} Class",
                            "description": f"Patient has a documented {family} allergy. Prescribed drug '{prescribed_medication}' belongs to this class.",
                        })
        return alerts
