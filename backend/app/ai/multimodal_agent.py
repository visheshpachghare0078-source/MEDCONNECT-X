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

_TEST_PLAIN_INFO: dict[str, dict[str, dict[str, str]]] = {
    "Hemoglobin": {
        "en": {
            "what": "It is a substance in your blood that carries oxygen throughout your body.",
            "low": "A low level may make you feel tired or weak.",
            "high": "A high level can happen for several reasons, such as dehydration.",
            "normal": "It is within the reference range listed in your report.",
        },
        "hi": {
            "what": "यह आपके खून में मौजूद एक तत्व है जो शरीर भर में ऑक्सीजन पहुंचाता है।",
            "low": "कम स्तर से आपको थकान या कमजोरी महसूस हो सकती है।",
            "high": "अधिक स्तर कई कारणों से हो सकता है, जैसे पानी की कमी।",
            "normal": "यह आपकी रिपोर्ट में दी गई सामान्य सीमा के अंदर है।",
        },
        "mr": {
            "what": "हे तुमच्या रक्तातील एक घटक आहे जो शरीरात ऑक्सिजन पोहोचवतो.",
            "low": "कमी पातळीमुळे थकवा किंवा अशक्तपणा जाणवू शकतो.",
            "high": "जास्त पातळी अनेक कारणांमुळे होऊ शकते, जसे की शरीरातील पाण्याची कमतरता.",
            "normal": "हे तुमच्या अहवालातील दिलेल्या संदर्भ मर्यादेत आहे.",
        },
    },
    "Fasting Blood Glucose": {
        "en": {
            "what": "It checks how much sugar is in your blood after not eating for several hours.",
            "low": "A low level may cause shakiness, sweating, or feeling dizzy.",
            "high": "A high level means your blood sugar is above the usual fasting range.",
            "normal": "It is within the reference range listed in your report.",
        },
        "hi": {
            "what": "यह कई घंटे बिना खाए रहने के बाद आपके खून में शुगर की मात्रा जांचता है।",
            "low": "कम स्तर से कंपकंपी, पसीना या चक्कर आ सकते हैं।",
            "high": "अधिक स्तर का मतलब है कि आपकी ब्लड शुगर सामान्य सीमा से ऊपर है।",
            "normal": "यह आपकी रिपोर्ट में दी गई सामान्य सीमा के अंदर है।",
        },
        "mr": {
            "what": "काही तास उपाशी राहिल्यानंतर तुमच्या रक्तातील साखरेचे प्रमाण हे तपासते.",
            "low": "कमी पातळीमुळे थरकाप, घाम येणे किंवा चक्कर येऊ शकते.",
            "high": "जास्त पातळी म्हणजे तुमची रक्तातील साखर सामान्य मर्यादेपेक्षा जास्त आहे.",
            "normal": "हे तुमच्या अहवालातील दिलेल्या संदर्भ मर्यादेत आहे.",
        },
    },
    "HbA1c": {
        "en": {
            "what": "It shows your average blood sugar level over the past 2 to 3 months.",
            "low": "A low level is usually worth reviewing with your doctor alongside other tests.",
            "high": "A high level suggests your average blood sugar has been higher than usual.",
            "normal": "It is within the reference range listed in your report.",
        },
        "hi": {
            "what": "यह पिछले 2 से 3 महीनों के दौरान आपकी औसत ब्लड शुगर दिखाता है।",
            "low": "कम स्तर को अन्य जांचों के साथ डॉक्टर से दिखाना उपयोगी है।",
            "high": "अधिक स्तर बताता है कि पिछले महीनों में आपकी औसत ब्लड शुगर थोड़ी ज्यादा रही है।",
            "normal": "यह आपकी रिपोर्ट में दी गई सामान्य सीमा के अंदर है।",
        },
        "mr": {
            "what": "हे गेल्या 2 ते 3 महिन्यांतील तुमच्या रक्तातील साखरेची सरासरी पातळी दाखवते.",
            "low": "कमी पातळी इतर तपासण्यांसोबत डॉक्टरांशी चर्चा करणे उपयुक्त ठरते.",
            "high": "जास्त पातळी दर्शवते की तुमची सरासरी ब्लड शुगर नेहमीपेक्षा जास्त होती.",
            "normal": "हे तुमच्या अहवालातील दिलेल्या संदर्भ मर्यादेत आहे.",
        },
    },
    "Platelet Count": {
        "en": {
            "what": "Platelets are tiny blood cells that help stop bleeding when you get a cut.",
            "low": "A low count can make bruising or bleeding happen more easily.",
            "high": "A high count can happen due to inflammation, recovery from illness, or other factors.",
            "normal": "It is within the reference range listed in your report.",
        },
        "hi": {
            "what": "प्लेटलेट्स खून की छोटी कोशिकाएं हैं जो चोट लगने पर खून रोकने में मदद करती हैं।",
            "low": "कम संख्या होने पर नील पड़ना या खून बहना आसानी से हो सकता है।",
            "high": "अधिक संख्या सूजन, बीमारी से उबरने या अन्य कारणों से हो सकती है।",
            "normal": "यह आपकी रिपोर्ट में दी गई सामान्य सीमा के अंदर है।",
        },
        "mr": {
            "what": "प्लेटलेट्स या रक्तातील लहान पेशी आहेत ज्या जखम झाल्यावर रक्तस्त्राव थांबवण्यास मदत करतात.",
            "low": "कमी संख्या असल्यास जखमेतून रक्त येणे किंवा अंगावर निळे डाग सहज पडू शकतात.",
            "high": "जास्त संख्या सूज, आजारपणातून बरे होणे किंवा इतर कारणांमुळे होऊ शकते.",
            "normal": "हे तुमच्या अहवालातील दिलेल्या संदर्भ मर्यादेत आहे.",
        },
    },
    "Serum Creatinine": {
        "en": {
            "what": "It is a waste product that helps doctors check how well your kidneys are working.",
            "low": "A low level is often harmless, though your doctor can confirm based on your history.",
            "high": "A high level can mean your kidneys may need a closer look, or you may be dehydrated.",
            "normal": "It is within the reference range listed in your report.",
        },
        "hi": {
            "what": "यह एक अपशिष्ट पदार्थ है जो यह जांचने में मदद करता है कि आपकी किडनी कैसे काम कर रही हैं।",
            "low": "कम स्तर अक्सर सामान्य होता है, फिर भी डॉक्टर आपकी स्थिति के अनुसार इसकी पुष्टि कर सकते हैं।",
            "high": "अधिक स्तर का मतलब हो सकता है कि किडनी की जांच की जरूरत है या शरीर में पानी कम है।",
            "normal": "यह आपकी रिपोर्ट में दी गई सामान्य सीमा के अंदर है।",
        },
        "mr": {
            "what": "हा एक टाकाऊ घटक आहे जो तुमच्या किडनी कशा काम करत आहेत हे तपासण्यास मदत करतो.",
            "low": "कमी पातळी अनेकदा सामान्य असते, तरीही डॉक्टर तुमच्या इतिहासानुसार खात्री करू शकतात.",
            "high": "जास्त पातळीमुळे किडनीची अधिक तपासणी करणे किंवा पाण्याची कमतरता असण्याची शक्यता असू शकते.",
            "normal": "हे तुमच्या अहवालातील दिलेल्या संदर्भ मर्यादेत आहे.",
        },
    },
    "Total Cholesterol": {
        "en": {
            "what": "It measures the total amount of cholesterol, a fat-like substance, in your blood.",
            "low": "A low level is usually reviewed together with your overall nutrition and health.",
            "high": "A high level may matter for heart health over time and is worth discussing.",
            "normal": "It is within the reference range listed in your report.",
        },
        "hi": {
            "what": "यह आपके खून में कुल कोलेस्ट्रॉल (एक वसा जैसा पदार्थ) की मात्रा मापता है।",
            "low": "कम स्तर को आपके समग्र पोषण और स्वास्थ्य के साथ देखा जाता है।",
            "high": "अधिक स्तर समय के साथ हृदय स्वास्थ्य के लिए महत्वपूर्ण हो सकता है।",
            "normal": "यह आपकी रिपोर्ट में दी गई सामान्य सीमा के अंदर है।",
        },
        "mr": {
            "what": "हे तुमच्या रक्तातील एकूण कोलेस्ट्रॉलचे (चरबीसारखा घटक) प्रमाण मोजते.",
            "low": "कमी पातळी तुमच्या एकूण पोषण आणि आरोग्यासोबत तपासली जाते.",
            "high": "जास्त पातळी कालांतराने हृदयाच्या आरोग्यासाठी महत्त्वाची ठरू शकते.",
            "normal": "हे तुमच्या अहवालातील दिलेल्या संदर्भ मर्यादेत आहे.",
        },
    },
}

_STATUS_BADGES: dict[str, dict[str, str]] = {
    "en": {
        "critical": "⚠️ CRITICAL",
        "high": "🔴 HIGH",
        "low": "🔴 LOW",
        "normal": "🟢 NORMAL",
        "unknown": "⚪ UNCLEAR RANGE",
    },
    "hi": {
        "critical": "⚠️ गंभीर (CRITICAL)",
        "high": "🔴 अधिक (HIGH)",
        "low": "🔴 कम (LOW)",
        "normal": "🟢 सामान्य (NORMAL)",
        "unknown": "⚪ सीमा स्पष्ट नहीं",
    },
    "mr": {
        "critical": "⚠️ तातडीचे (CRITICAL)",
        "high": "🔴 जास्त (HIGH)",
        "low": "🔴 कमी (LOW)",
        "normal": "🟢 सामान्य (NORMAL)",
        "unknown": "⚪ मर्यादा स्पष्ट नाही",
    },
}

_ADVICE_TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "discuss": "Please discuss this result with your doctor.",
        "urgent": "This result is marked critical in the report. Please seek prompt medical help.",
        "missing_range": "The reference range for this test is missing or unclear in the report, so please confirm it with your lab or doctor.",
        "generic_what": "This is a lab measurement listed in your report.",
        "generic_low": "This result is below the reference range listed in the report.",
        "generic_high": "This result is above the reference range listed in the report.",
        "generic_normal": "This result is within the reference range listed in the report.",
    },
    "hi": {
        "discuss": "कृपया इस परिणाम के बारे में अपने डॉक्टर से बात करें।",
        "urgent": "रिपोर्ट में यह परिणाम गंभीर (critical) चिह्नित है। कृपया तुरंत डॉक्टर से संपर्क करें।",
        "missing_range": "इस जांच की सामान्य सीमा रिपोर्ट में उपलब्ध या स्पष्ट नहीं है, कृपया लैब या डॉक्टर से पुष्टि करें।",
        "generic_what": "यह आपकी रिपोर्ट में दर्ज एक लैब जांच है।",
        "generic_low": "यह परिणाम रिपोर्ट में दी गई सीमा से कम है।",
        "generic_high": "यह परिणाम रिपोर्ट में दी गई सीमा से अधिक है।",
        "generic_normal": "यह परिणाम रिपोर्ट में दी गई सामान्य सीमा के अंदर है।",
    },
    "mr": {
        "discuss": "कृपया या निकालाबद्दल तुमच्या डॉक्टरांशी चर्चा करा.",
        "urgent": "अहवालात हा निकाल तातडीचा (critical) म्हणून चिन्हांकित केला आहे. कृपया त्वरित वैद्यकीय मदत घ्या.",
        "missing_range": "या तपासणीची संदर्भ मर्यादा अहवालात दिलेली नाही किंवा अस्पष्ट आहे; कृपया लॅब किंवा डॉक्टरांकडून खात्री करा.",
        "generic_what": "ही तुमच्या अहवालातील एक लॅब तपासणी आहे.",
        "generic_low": "हा निकाल अहवालातील संदर्भ मर्यादेपेक्षा कमी आहे.",
        "generic_high": "हा निकाल अहवालातील संदर्भ मर्यादेपेक्षा जास्त आहे.",
        "generic_normal": "हा निकाल अहवालातील संदर्भ मर्यादेत आहे.",
    },
}


class MedicalReportAnalyzer:
    """Friendly plain-language + clinical summarization of medical reports."""

    _REFERENCE_BOUNDS: dict[str, tuple[float, float]] = {
        "Hemoglobin": (12.0, 17.5),
        "Fasting Blood Glucose": (70.0, 100.0),
        "HbA1c": (0.0, 5.69),
        "Platelet Count": (150000.0, 450000.0),
        "Serum Creatinine": (0.6, 1.3),
        "Total Cholesterol": (0.0, 200.0),
    }

    @staticmethod
    def _parse_reference_range(reference_range: str | None) -> tuple[float | None, float | None]:
        """Parse a numeric reference range supplied by the lab report."""
        if not reference_range:
            return None, None
        import re

        cleaned = reference_range.replace(",", "").strip()
        between = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(\d+(?:\.\d+)?)", cleaned, re.I)
        if between:
            return float(between.group(1)), float(between.group(2))
        upper = re.search(r"(?:<|<=|≤|under|up\s+to)\s*(\d+(?:\.\d+)?)", cleaned, re.I)
        if upper:
            return 0.0, float(upper.group(1))
        lower = re.search(r"(?:>|>=|≥|above)\s*(\d+(?:\.\d+)?)", cleaned, re.I)
        if lower:
            return float(lower.group(1)), None
        return None, None

    @staticmethod
    def _is_marked_critical(combined_text: str, marker_name: str) -> bool:
        """Flag critical ONLY when the report itself marks the test as critical/panic."""
        import re

        lowered = combined_text.lower()
        name_lower = marker_name.lower()
        for line in lowered.splitlines():
            if name_lower in line and re.search(r"\b(critical|panic)\b", line):
                return True
        return False

    @classmethod
    def _build_explanation(
        cls,
        *,
        marker_name: str,
        value: float,
        unit: str,
        status_flag: str,
        reference_range: str,
        reference_source: str,
        lang: str,
    ) -> str:
        info = _TEST_PLAIN_INFO.get(marker_name, {}).get(lang) or _TEST_PLAIN_INFO.get(
            marker_name, {}
        ).get("en")
        advice = _ADVICE_TEMPLATES[lang]
        what = info["what"] if info else advice["generic_what"]

        if status_flag == "critical":
            detail = (
                f"Your {marker_name} is {value} {unit}, which is marked critical in your report."
                if lang == "en"
                else f"{marker_name}: {value} {unit}."
            )
            return f"{detail} {what} {advice['urgent']}"
        if status_flag == "low":
            lead = (
                f"Your {marker_name} is lower than the reference range ({reference_range})."
                if lang == "en"
                else f"{marker_name} ({value} {unit}) — {info['low'] if info else advice['generic_low']}"
            )
            effect = info["low"] if info else advice["generic_low"]
            return (
                f"{lead} {what} {effect} {advice['discuss']}"
                if lang == "en"
                else f"{what} {lead} {advice['discuss']}"
            )
        if status_flag == "high":
            lead = (
                f"Your {marker_name} is higher than the reference range ({reference_range})."
                if lang == "en"
                else f"{marker_name} ({value} {unit}) — {info['high'] if info else advice['generic_high']}"
            )
            effect = info["high"] if info else advice["generic_high"]
            return (
                f"{lead} {what} {effect} {advice['discuss']}"
                if lang == "en"
                else f"{what} {lead} {advice['discuss']}"
            )
        if status_flag == "normal":
            normal_msg = info["normal"] if info else advice["generic_normal"]
            return f"{what} {normal_msg}"
        if reference_source == "missing":
            return f"{what} {advice['missing_range']}"
        return f"{what} {advice['discuss']}"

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
        """Extract biomarkers, flag findings vs report range, and explain simply in en/hi/mr."""
        combined = "\n".join(
            part.strip()
            for part in (title, notes or "", raw_text or "")
            if part and part.strip()
        )
        biomarkers = ClinicalOCREngine.parse_lab_values(combined)
        intake = NLPEngine.extract_structured_intake(combined)
        lang = locale if locale in _REPORT_SUMMARY_INTRO else "en"
        badges = _STATUS_BADGES[lang]

        abnormal_findings: list[dict[str, Any]] = []
        explanations: list[dict[str, Any]] = []

        for marker in biomarkers:
            name = marker["test_name"]
            val = float(marker["measured_value"])
            unit = marker["unit"]
            report_ref = (marker.get("reference_range") or "").strip()

            low, high = cls._parse_reference_range(report_ref)
            reference_source = "report" if (low is not None or high is not None) else "missing"
            if reference_source == "missing":
                fallback_bounds = cls._REFERENCE_BOUNDS.get(name)
                if fallback_bounds is not None:
                    low, high = fallback_bounds
                    reference_source = "standard_fallback"

            if cls._is_marked_critical(combined, name):
                status_flag = "critical"
            elif low is not None and val < low:
                status_flag = "low"
            elif high is not None and val > high:
                status_flag = "high"
            elif low is not None or high is not None:
                status_flag = "normal"
            else:
                status_flag = "unknown"

            marker["status"] = status_flag
            marker["status_badge"] = badges[status_flag]
            marker["reference_source"] = reference_source

            explanation_text = cls._build_explanation(
                marker_name=name,
                value=val,
                unit=unit,
                status_flag=status_flag,
                reference_range=report_ref or "not specified in report",
                reference_source=reference_source,
                lang=lang,
            )
            entry = {
                "test_name": name,
                "result": f"{val} {unit}".strip(),
                "value": val,
                "unit": unit,
                "reference_range": report_ref or "Not provided in report",
                "reference_source": reference_source,
                "status": status_flag,
                "status_badge": badges[status_flag],
                "explanation": explanation_text,
            }
            explanations.append(entry)

            if status_flag in ("critical", "low", "high"):
                abnormal_findings.append(
                    {
                        "marker": name,
                        "value": val,
                        "unit": unit,
                        "status": status_flag,
                        "status_badge": badges[status_flag],
                        "reference_range": report_ref or "Not provided in report",
                        "explanation": explanation_text,
                    }
                )

        # Put critical/abnormal findings first so the most important items appear at the top.
        severity_order = {"critical": 0, "high": 1, "low": 2, "unknown": 3, "normal": 4}
        explanations.sort(key=lambda item: severity_order.get(item["status"], 5))
        abnormal_findings.sort(key=lambda item: severity_order.get(item["status"], 5))
        top_findings = explanations[:5]

        symptom_names = [s.name for s in intake.symptoms]
        intro = _REPORT_SUMMARY_INTRO[lang]

        if abnormal_findings:
            flagged_str = ", ".join(
                f"{f['marker']} ({f['value']} {f['unit']}, {f['status_badge']})"
                for f in abnormal_findings
            )
            has_critical = any(f["status"] == "critical" for f in abnormal_findings)
            urgent_note = (
                f" {_ADVICE_TEMPLATES[lang]['urgent']}"
                if has_critical
                else ""
            )
            if lang == "hi":
                plain_summary = (
                    f"{intro} ('{title}'): {len(biomarkers)} जांच मिलीं; "
                    f"सामान्य सीमा से बाहर परिणाम: {flagged_str}।{urgent_note} "
                    f"{_ADVICE_TEMPLATES[lang]['discuss']}"
                )
            elif lang == "mr":
                plain_summary = (
                    f"{intro} ('{title}'): {len(biomarkers)} चाचण्या आढळल्या; "
                    f"संदर्भ मर्यादेबाहेरील निष्कर्ष: {flagged_str}.{urgent_note} "
                    f"{_ADVICE_TEMPLATES[lang]['discuss']}"
                )
            else:
                plain_summary = (
                    f"{intro} for '{title}': {len(biomarkers)} test(s) found; "
                    f"out-of-range finding(s): {flagged_str}.{urgent_note} "
                    f"{_ADVICE_TEMPLATES[lang]['discuss']}"
                )
        elif biomarkers:
            if lang == "hi":
                plain_summary = (
                    f"{intro} ('{title}'): {len(biomarkers)} जांच मिलीं और सभी "
                    "रिपोर्ट में दी गई संदर्भ सीमा के भीतर हैं।"
                )
            elif lang == "mr":
                plain_summary = (
                    f"{intro} ('{title}'): {len(biomarkers)} चाचण्या आढळल्या आणि त्या "
                    "अहवालातील संदर्भ मर्यादेत आहेत."
                )
            else:
                plain_summary = (
                    f"{intro} for '{title}': {len(biomarkers)} test(s) found within the "
                    "reference range shown on the report."
                )
        else:
            if lang == "hi":
                plain_summary = (
                    f"{intro} ('{title}'): कोई स्पष्ट संख्यात्मक जांच मान नहीं मिला "
                    f"({attachment_count} संलग्नक)। कृपया अपने डॉक्टर के साथ मूल रिपोर्ट देखें।"
                )
            elif lang == "mr":
                plain_summary = (
                    f"{intro} ('{title}'): स्पष्ट संख्यात्मक तपासणी मूल्ये आढळली नाहीत "
                    f"({attachment_count} संलग्नके). कृपया मूळ अहवाल डॉक्टरांसोबत तपासा."
                )
            else:
                plain_summary = (
                    f"{intro} for '{title}' ({category}): no clear numeric lab values were "
                    f"detected ({attachment_count} attachment(s)). Please review the original report "
                    "with your doctor rather than guessing missing details."
                )

        doctor_discussion_points: list[str] = []
        if any(f["status"] == "critical" for f in abnormal_findings):
            doctor_discussion_points.append(_ADVICE_TEMPLATES[lang]["urgent"])
        for finding in abnormal_findings[:3]:
            if lang == "hi":
                doctor_discussion_points.append(
                    f"अपने डॉक्टर से पूछें कि {finding['marker']} ({finding['value']} {finding['unit']}, {finding['status_badge']}) का आपके लिए क्या अर्थ है और क्या दोबारा जांच की आवश्यकता है।"
                )
            elif lang == "mr":
                doctor_discussion_points.append(
                    f"तुमच्या डॉक्टरांना विचारा की {finding['marker']} ({finding['value']} {finding['unit']}, {finding['status_badge']}) याचा अर्थ काय आहे आणि पुन्हा तपासणी आवश्यक आहे का."
                )
            else:
                doctor_discussion_points.append(
                    f"Ask your doctor what your {finding['marker']} ({finding['value']} {finding['unit']}, {finding['status']}) means for you and whether a repeat test is needed."
                )
        if not doctor_discussion_points and biomarkers:
            if lang == "hi":
                doctor_discussion_points.append(
                    "अपने डॉक्टर से पूछें कि क्या ये परिणाम आपके लक्षणों के साथ संतोषजनक हैं।"
                )
            elif lang == "mr":
                doctor_discussion_points.append(
                    "तुमच्या डॉक्टरांना विचारा की हे निष्कर्ष तुमच्या लक्षणांसोबत समाधानकारक आहेत का."
                )
            else:
                doctor_discussion_points.append(
                    "Ask your doctor if these results look reassuring alongside how you have been feeling."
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
        localized_disclaimers = {
            "en": (
                "This explanation is for understanding your report only. It is not a medical "
                "diagnosis and does not recommend medicines or dosages. Always confirm results "
                "with your doctor."
            ),
            "hi": (
                "यह व्याख्या केवल आपकी रिपोर्ट समझने के लिए है। यह कोई चिकित्सीय निदान नहीं है "
                "और न ही किसी दवा या खुराक की सलाह देती है। कृपया परिणाम हमेशा अपने डॉक्टर से सत्यापित करें।"
            ),
            "mr": (
                "हे स्पष्टीकरण फक्त तुमचा अहवाल समजून घेण्यासाठी आहे. हे वैद्यकीय निदान नाही आणि "
                "कोणत्याही औषधांचा किंवा मात्रेचा सल्ला देत नाही. कृपया निष्कर्ष नेहमी तुमच्या डॉक्टरांकडून तपासून घ्या."
            ),
        }

        return {
            "title": title,
            "category": category,
            "locale": lang,
            "confidence": confidence,
            "confidence_is_calibrated": False,
            "plain_language_summary": plain_summary,
            "top_findings": top_findings,
            "explanations": explanations,
            "doctor_discussion_points": doctor_discussion_points,
            "clinician_summary": clinician_bullets,
            "biomarkers": biomarkers,
            "abnormal_findings": abnormal_findings,
            "extracted_symptoms": symptom_names,
            "follow_up_questions": follow_up_questions,
            "requires_doctor_approval": True,
            "disclaimer": localized_disclaimers.get(lang, localized_disclaimers["en"]),
        }
