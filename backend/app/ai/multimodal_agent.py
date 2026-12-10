"""Multimodal, preventive health, audio consultation, and agentic workflow AI helpers."""

from __future__ import annotations

from typing import Any

from app.ai.nlp_engine import NLPEngine
from app.ai.llm_client import LLMClient
from app.ai.ocr_engine import ClinicalOCREngine
from app.ml.predictive_analytics import HealthcareAnalyticsEngine
from app.ml.request_category_classifier import RequestCategoryClassifier
from app.safety.safety_engine import HealthcareSafetyEngine


_PREVENTIVE_TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "low": "Vitals and risk markers are currently within stable preventive ranges.",
        "moderate": "Moderate cardiometabolic trend detected; schedule a preventive clinician check-in.",
        "high": "Elevated risk indicators observed; prioritize prompt doctor review.",
        "insufficient_data": "Not enough recent clinical readings are available for a screening summary.",
    },
    "hi": {
        "low": "आपके वाइटल्स और जोखिम संकेतक वर्तमान में सामान्य निवारक सीमा में हैं।",
        "moderate": "मध्यम जोखिम प्रवृत्ति देखी गई है; डॉक्टर से निवारक परामर्श लें।",
        "high": "उच्च जोखिम संकेतक पाए गए हैं; कृपया शीघ्र डॉक्टर की समीक्षा कराएं।",
        "insufficient_data": "स्क्रीनिंग सारांश के लिए हाल के पर्याप्त स्वास्थ्य माप उपलब्ध नहीं हैं।",
    },
    "mr": {
        "low": "तुमचे व्हायटल्स आणि जोखीम निर्देशक सध्या सामान्य मर्यादेत आहेत.",
        "moderate": "मध्यम जोखीम प्रवृत्ती आढळली आहे; डॉक्टरांचा प्रतिबंधात्मक सल्ला घ्या.",
        "high": "उच्च जोखीम निर्देशक आढळले आहेत; कृपया त्वरित डॉक्टरांची तपासणी करा.",
        "insufficient_data": "स्क्रीनिंग सारांशासाठी अलीकडील पुरेशी आरोग्य मोजमाप उपलब्ध नाहीत.",
    },
}


class PreventiveInsightsEngine:
    """Generates explainable, personalized preventive care insights from vitals and history."""

    @classmethod
    def generate_insights(
        cls,
        *,
        vitals: list[dict[str, Any]],
        active_medications: list[str],
        age: int | None = None,
        locale: str = "en",
    ) -> dict[str, Any]:
        """Summarize observed vital signals; missing readings are never substituted with normal defaults."""
        latest_by_type: dict[str, float] = {}
        series_by_type: dict[str, list[float]] = {}
        abnormal_count = 0
        units: dict[str, str] = {}
        for item in vitals:
            vital_type = str(item.get("vital_type", "")).lower()
            value = float(item.get("value", 0.0))
            latest_by_type[vital_type] = value
            series_by_type.setdefault(vital_type, []).append(value)
            units[vital_type] = str(item.get("unit", ""))
            if item.get("is_abnormal"):
                abnormal_count += 1

        systolic_bp = latest_by_type.get("bp_systolic", latest_by_type.get("systolic_bp"))
        heart_rate = latest_by_type.get("heart_rate")
        spo2 = latest_by_type.get("spo2")
        glucose = latest_by_type.get("glucose")
        steps = latest_by_type.get("steps")
        sleep_hours = latest_by_type.get("sleep_hours")

        # This screen does not collect enough validated cardiovascular inputs
        # (including smoking status and cholesterol) to present a risk score.
        cvd = {
            "risk_score_points": None,
            "risk_category": "not_assessed",
            "factors_analyzed": {
                "age": age,
                "systolic_bp": systolic_bp,
                "glucose": glucose,
                "is_smoker": None,
                "total_cholesterol": None,
            },
            "clinical_disclaimer": "No cardiovascular prediction is calculated by this screen; required inputs and validation are incomplete.",
        }
        anomalies = {
            vital_type: HealthcareAnalyticsEngine.detect_vital_anomalies(values)
            for vital_type, values in series_by_type.items()
            if len(values) >= 4
        }

        factors: list[dict[str, Any]] = []
        recommendations: list[str] = []
        if systolic_bp is not None and systolic_bp >= 130:
            factors.append({"factor": "Elevated Systolic BP", "value": systolic_bp, "impact": "high" if systolic_bp >= 140 else "moderate"})
            recommendations.append("Review the blood pressure trend with your doctor; confirm readings using a validated method.")
        if glucose is not None and glucose >= 126:
            factors.append({"factor": "Elevated Blood Glucose", "value": glucose, "impact": "high"})
            recommendations.append("Discuss the glucose result and whether confirmatory testing is appropriate with your doctor.")
        if spo2 is not None and spo2 < 95:
            factors.append({"factor": "Reduced SpO2", "value": spo2, "impact": "high"})
            recommendations.append("Re-check oxygen saturation at rest and contact your clinician if shortness of breath occurs.")
        if heart_rate is not None and (heart_rate > 100 or heart_rate < 50):
            factors.append({"factor": "Out-of-range Heart Rate", "value": heart_rate, "impact": "moderate"})
            recommendations.append("Review the resting heart-rate reading with your doctor, especially if symptoms are present.")
        if steps is not None and steps < 5000:
            factors.append({"factor": "Low Daily Activity (Wearable)", "value": steps, "impact": "low"})
            recommendations.append("Discuss a safe activity target with your doctor before changing your routine.")
        if sleep_hours is not None and sleep_hours < 6.5:
            factors.append({"factor": "Short Sleep Duration (Wearable)", "value": sleep_hours, "impact": "low"})
            recommendations.append("Review sleep patterns and relevant health concerns with your care team.")

        profile_tiers = []
        if systolic_bp is not None:
            profile_tiers.append("high" if systolic_bp >= 140 else "moderate" if systolic_bp >= 130 else "low")
        if glucose is not None:
            profile_tiers.append("high" if glucose >= 126 else "moderate" if glucose >= 100 else "low")
        if spo2 is not None:
            profile_tiers.append("high" if spo2 < 92 else "moderate" if spo2 < 95 else "low")
        if abnormal_count or any(result.get("has_anomaly") for result in anomalies.values()):
            profile_tiers.append("moderate")

        risk_level = (
            "insufficient_data"
            if not profile_tiers
            else "high" if "high" in profile_tiers
            else "moderate" if "moderate" in profile_tiers
            else "low"
        )
        data_points = len(vitals)
        # Kept for API compatibility only. This is a data-volume heuristic, not calibrated confidence.
        legacy_confidence = round(min(0.95, 0.45 + 0.08 * min(data_points, 6)), 2)
        lang = locale if locale in _PREVENTIVE_TRANSLATIONS else "en"

        disease_risk_profiles = [
            {
                "condition": "Blood pressure threshold signal",
                "risk_tier": "not_assessed" if systolic_bp is None else ("high" if systolic_bp >= 140 else "moderate" if systolic_bp >= 130 else "low"),
                "confidence": legacy_confidence,
                "confidence_is_calibrated": False,
                "key_signal": f"Systolic BP {systolic_bp} {units.get('bp_systolic', units.get('systolic_bp', ''))}".strip() if systolic_bp is not None else "No recent systolic blood pressure reading",
            },
            {
                "condition": "Blood glucose threshold signal",
                "risk_tier": "not_assessed" if glucose is None else ("high" if glucose >= 126 else "moderate" if glucose >= 100 else "low"),
                "confidence": legacy_confidence,
                "confidence_is_calibrated": False,
                "key_signal": f"Glucose {glucose} {units.get('glucose', '')}".strip() if glucose is not None else "No recent glucose reading",
            },
            {
                "condition": "Oxygen saturation threshold signal",
                "risk_tier": "not_assessed" if spo2 is None else ("high" if spo2 < 92 else "moderate" if spo2 < 95 else "low"),
                "confidence": legacy_confidence,
                "confidence_is_calibrated": False,
                "key_signal": f"SpO2 {spo2} {units.get('spo2', '%')}" if spo2 is not None else "No recent SpO2 reading",
            },
        ]
        if not recommendations:
            recommendations.append(
                "Add recent readings for blood pressure, glucose, or oxygen saturation to view rule-based screening signals."
                if risk_level == "insufficient_data"
                else "Continue tracking readings and review changes with your care team."
            )

        return {
            "risk_level": risk_level,
            "confidence": legacy_confidence,
            "confidence_is_calibrated": False,
            "localized_summary": _PREVENTIVE_TRANSLATIONS[lang][risk_level],
            "locale": lang,
            "disease_risk_profiles": disease_risk_profiles,
            "cardiovascular_risk": cvd,
            "vital_anomalies": anomalies,
            "contributing_factors": factors,
            "recommendations": recommendations,
            "active_medications_count": len(active_medications),
            "data_points_used": data_points,
            "screening_method": "threshold_rules_not_clinically_validated",
            "doctor_review_required": True,
            "disclaimer": "Rule-based screening aid, not a diagnosis or validated risk prediction. Requires clinician review.",
        }



class ClinicalWorkflowAgent:
    """Multi-step agentic workflow orchestrator with explainable reasoning trace."""

    @classmethod
    def run(
        cls,
        *,
        statement: str,
        medications: list[str] | None = None,
        allergies: list[str] | None = None,
        recent_vitals: list[float] | None = None,
    ) -> dict[str, Any]:
        """Execute intake NLP -> request routing -> safety check -> anomaly check."""
        trace: list[dict[str, Any]] = []
        actions: list[str] = []

        # Step 1: Multilingual NLP intake
        intake = NLPEngine.extract_structured_intake(statement)
        has_severe = any(s.severity == "severe" for s in intake.symptoms)
        urgency_hint = "urgent" if has_severe else "routine"
        trace.append(
            {
                "step": 1,
                "tool": "NLPEngine.extract_structured_intake",
                "output_summary": f"Detected language={intake.detected_language}, symptoms={len(intake.symptoms)}, urgency={urgency_hint}",
            }
        )
        if urgency_hint == "urgent":
            actions.append("Prioritize same-day clinician triage queue.")
        else:
            actions.append("Attach structured intake to patient pre-visit chart.")

        # Step 2: ML Request Category Routing
        routing = RequestCategoryClassifier.classify(statement)
        routed_category = routing.get("category") or "general_coordination"
        trace.append(
            {
                "step": 2,
                "tool": "RequestCategoryClassifier.classify",
                "output_summary": f"Routed category={routed_category} (score={routing.get('score')})",
            }
        )
        actions.append(f"Route workflow ticket to '{routed_category}' queue.")

        # Step 3: Medication & Allergy Safety Check
        safety_result = None
        if medications:
            interactions = HealthcareSafetyEngine.check_medication_interactions(medications)
            allergy_warnings: list[dict[str, Any]] = []
            merged_allergies = allergies or intake.allergies_mentioned
            for med in medications:
                allergy_warnings.extend(
                    HealthcareSafetyEngine.check_allergies(med, merged_allergies)
                )
            all_warnings = interactions + allergy_warnings
            safety_result = {
                "warnings": all_warnings,
                "has_warnings": len(all_warnings) > 0,
            }
            trace.append(
                {
                    "step": 3,
                    "tool": "HealthcareSafetyEngine.check_medication_interactions",
                    "output_summary": f"Warnings={len(all_warnings)}",
                }
            )
            if all_warnings:
                actions.append("Flag medication/allergy interaction warning for doctor review.")

        # Step 4: Vitals Anomaly Check
        anomaly_result = None
        if recent_vitals and len(recent_vitals) >= 4:
            anomaly_result = HealthcareAnalyticsEngine.detect_vital_anomalies(recent_vitals)
            trace.append(
                {
                    "step": len(trace) + 1,
                    "tool": "HealthcareAnalyticsEngine.detect_vital_anomalies",
                    "output_summary": f"has_anomaly={anomaly_result.get('has_anomaly')}, z_score={anomaly_result.get('z_score')}",
                }
            )
            if anomaly_result.get("has_anomaly"):
                actions.append("Create clinical vital-anomaly alert for connected physician.")

        confidence = round(min(0.95, 0.6 + 0.1 * len(trace)), 2)
        return {
            "agent": "MEDCONNECT-WorkflowAgent-v1",
            "confidence": confidence,
            "confidence_is_calibrated": False,
            "intake": intake.model_dump(),
            "routing": {
                "category": routed_category,
                "category_label": routing.get("category_label"),
                "score": routing.get("score"),
            },
            "safety": safety_result,
            "vitals_anomaly": anomaly_result,
            "recommended_workflow_actions": actions,
            "explainability_trace": trace,
            "requires_doctor_approval": True,
        }


class AudioConsultationSummarizer:
    """Summarizes audio consultation transcripts into SOAP-style draft notes."""

    @classmethod
    def summarize(
        cls,
        *,
        transcript: str,
        duration_seconds: int = 0,
        language: str | None = None,
    ) -> dict[str, Any]:
        """Convert consultation transcript into structured clinical SOAP draft."""
        intake = NLPEngine.extract_structured_intake(transcript)
        detected_lang = language or intake.detected_language
        has_severe = any(s.severity == "severe" for s in intake.symptoms)
        urgency_hint = "urgent" if has_severe else "routine"
        symptom_names = [s.name for s in intake.symptoms]

        subjective = (
            f"Patient reported: {', '.join(symptom_names)}"
            if symptom_names
            else transcript[:280].strip()
        )
        objective = "No objective measurements were captured from the transcript."
        assessment = (
            f"Draft clinical triage impression ({urgency_hint}); pending physician verification."
        )
        plan = [
            "Confirm reported symptoms and medication history with patient.",
            "Review any uploaded lab reports or wearable vital trends.",
        ]
        if intake.missing_information:
            plan.append(f"Clarify: {intake.missing_information[0]}")

        return {
            "detected_language": detected_lang,
            "soap_draft": {
                "subjective": subjective,
                "objective": objective,
                "assessment": assessment,
                "plan": plan,
            },
            "extracted_symptoms": symptom_names,
            "urgency_hint": urgency_hint,
            "requires_doctor_approval": True,
            "draft_method": "rules_fallback",
        }

    @classmethod
    async def summarize_with_configured_llm(
        cls,
        *,
        transcript: str,
        duration_seconds: int = 0,
        language: str | None = None,
    ) -> dict[str, Any]:
        """Create a source-grounded draft when configured, otherwise use the local fallback."""
        fallback = cls.summarize(
            transcript=transcript,
            duration_seconds=duration_seconds,
            language=language,
        )
        client = LLMClient()
        if not client.is_configured():
            return fallback

        generated = await client.generate_structured_json(
            system_prompt=(
                "You draft clinical SOAP notes from a consultation transcript. "
                "Use only information stated in the transcript. Do not infer a diagnosis, "
                "invent examination findings, measurements, medication doses, or treatment. "
                "Put missing information in the plan as a question for the doctor. "
                "This is an unsigned draft that requires doctor review. Return JSON with "
                "subjective, objective, assessment, and plan (an array of strings)."
            ),
            user_prompt=(
                f"Transcript language: {language or fallback['detected_language']}\n"
                f"Duration seconds: {duration_seconds}\n"
                f"Transcript:\n{transcript}"
            ),
            schema={
                "type": "object",
                "properties": {
                    "subjective": {"type": "string"},
                    "objective": {"type": "string"},
                    "assessment": {"type": "string"},
                    "plan": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["subjective", "objective", "assessment", "plan"],
            },
            temperature=0.1,
        )
        plan = generated.get("plan")
        required_text = ("subjective", "objective", "assessment")
        if not all(isinstance(generated.get(key), str) for key in required_text) or not isinstance(plan, list):
            return fallback
        return {
            **fallback,
            "soap_draft": {
                "subjective": generated["subjective"][:2000],
                "objective": generated["objective"][:2000],
                "assessment": generated["assessment"][:2000],
                "plan": [item[:1000] for item in plan if isinstance(item, str)][:10],
            },
            "draft_method": "configured_llm",
        }


_REPORT_SUMMARY_INTRO: dict[str, str] = {
    "en": "Report analysis summary",
    "hi": "चिकित्सा रिपोर्ट का सारांश",
    "mr": "वैद्यकीय अहवालाचा सारांश",
}


class MedicalReportAnalyzer:
    """Intelligent analysis and plain-language + clinical summarization of medical reports."""

    _REFERENCE_BOUNDS: dict[str, tuple[float, float]] = {
        "Hemoglobin": (12.0, 17.5),
        "Fasting Blood Glucose": (70.0, 100.0),
        "HbA1c": (0.0, 5.69),
        "Platelet Count": (150000.0, 450000.0),
        "Serum Creatinine": (0.6, 1.3),
        "Total Cholesterol": (0.0, 200.0),
    }

    @classmethod
    def analyze(
        cls,
        *,
        title: str,
        category: str,
        notes: str | None = None,
        raw_text: str | None = None,
        attachment_count: int = 0,
        locale: str = "en",
    ) -> dict[str, Any]:
        """Extract biomarkers, flag abnormal findings, and summarize report for doctor & patient."""
        combined = "\n".join(
            part.strip()
            for part in (title, notes or "", raw_text or "")
            if part and part.strip()
        )
        biomarkers = ClinicalOCREngine.parse_lab_values(combined)
        intake = NLPEngine.extract_structured_intake(combined)

        abnormal_findings: list[dict[str, Any]] = []
        for marker in biomarkers:
            name = marker["test_name"]
            val = float(marker["measured_value"])
            bounds = cls._REFERENCE_BOUNDS.get(name)
            status_flag = "normal"
            if bounds:
                low, high = bounds
                if val < low:
                    status_flag = "low"
                elif val > high:
                    status_flag = "high"
            marker["status"] = status_flag
            if status_flag != "normal":
                abnormal_findings.append(
                    {
                        "marker": name,
                        "value": val,
                        "unit": marker["unit"],
                        "status": status_flag,
                        "reference_range": marker["reference_range"],
                    }
                )

        symptom_names = [s.name for s in intake.symptoms]
        lang = locale if locale in _REPORT_SUMMARY_INTRO else "en"
        intro = _REPORT_SUMMARY_INTRO[lang]

        if abnormal_findings:
            flagged_str = ", ".join(
                f"{f['marker']} ({f['value']} {f['unit']}, {f['status']})"
                for f in abnormal_findings
            )
            plain_summary = (
                f"{intro} for '{title}': {len(biomarkers)} lab marker(s) detected; "
                f"out-of-range finding(s): {flagged_str}. Please review with your doctor."
            )
        elif biomarkers:
            plain_summary = (
                f"{intro} for '{title}': {len(biomarkers)} lab marker(s) parsed within standard reference bounds."
            )
        else:
            plain_summary = (
                f"{intro} for '{title}' ({category}): clinical note captured with "
                f"{attachment_count} attachment(s)."
            )

        clinician_bullets = [
            f"Record: {title} ({category}) | Attachments: {attachment_count}",
            f"Parsed biomarkers: {len(biomarkers)} | Out-of-range: {len(abnormal_findings)}",
        ]
        if symptom_names:
            clinician_bullets.append(f"Clinical entities: {', '.join(symptom_names)}")

        follow_up_questions = list(intake.missing_information[:2])
        if abnormal_findings:
            follow_up_questions.insert(
                0,
                f"Confirm clinical context for {abnormal_findings[0]['marker']} ({abnormal_findings[0]['value']} {abnormal_findings[0]['unit']}).",
            )

        confidence = 0.88 if biomarkers else (0.74 if notes else 0.58)

        return {
            "title": title,
            "category": category,
            "locale": lang,
            "confidence": confidence,
            "confidence_is_calibrated": False,
            "plain_language_summary": plain_summary,
            "clinician_summary": clinician_bullets,
            "biomarkers": biomarkers,
            "abnormal_findings": abnormal_findings,
            "extracted_symptoms": symptom_names,
            "follow_up_questions": follow_up_questions,
            "requires_doctor_approval": True,
            "disclaimer": "AI report summary is a decision-support aid and requires clinician verification.",
        }
