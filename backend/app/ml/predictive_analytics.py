"""Patient vital signs anomaly detection and risk estimation pipelines."""

from __future__ import annotations

from typing import Any
import numpy as np


class HealthcareAnalyticsEngine:
    """Supervised risk estimation and unsupervised anomaly detection."""

    @classmethod
    def detect_vital_anomalies(cls, historical_readings: list[float]) -> dict[str, Any]:
        """Detect statistical outliers in a patient's historical vital sign trajectory."""
        if len(historical_readings) < 4:
            return {"has_anomaly": False, "reason": "Insufficient historical points (minimum 4 required)."}

        baseline = np.array(historical_readings[:-1])
        latest = float(historical_readings[-1])
        mean = float(np.mean(baseline))
        std = float(np.std(baseline))

        # Z-score compared to established baseline
        z_score = abs(latest - mean) / (std if std > 1e-6 else 1.0)
        is_anomaly = bool(z_score > 2.5)

        return {
            "has_anomaly": is_anomaly,
            "latest_value": latest,
            "baseline_mean": round(mean, 2),
            "baseline_std": round(std, 2),
            "z_score": round(float(z_score), 2),
            "alert": "Abrupt physiological shift detected compared to personal baseline." if is_anomaly else "Normal personal trend."
        }

    @classmethod
    def calculate_cardiovascular_risk_score(
        cls,
        age: int,
        systolic_bp: float,
        total_cholesterol: float | None = None,
        is_smoker: bool = False,
        has_diabetes: bool = False,
    ) -> dict[str, Any]:
        """Evidence-grounded 10-year Framingham/ASCVD simplified risk categorization.

        Note: Research and triage aid only; does not constitute a diagnostic pronouncement.
        """
        score = 0
        # Age weights
        if age >= 65:
            score += 4
        elif age >= 50:
            score += 2
        elif age >= 40:
            score += 1

        # Blood pressure weights
        if systolic_bp >= 160:
            score += 3
        elif systolic_bp >= 140:
            score += 2
        elif systolic_bp >= 130:
            score += 1

        # Comorbidities
        if has_diabetes:
            score += 2
        if is_smoker:
            score += 2
        if total_cholesterol and total_cholesterol > 240:
            score += 2

        risk_category = "low"
        if score >= 6:
            risk_category = "high"
        elif score >= 3:
            risk_category = "moderate"

        return {
            "risk_score_points": score,
            "risk_category": risk_category,  # low, moderate, high
            "factors_analyzed": {
                "age": age,
                "systolic_bp": systolic_bp,
                "has_diabetes": has_diabetes,
                "is_smoker": is_smoker,
                "total_cholesterol": total_cholesterol,
            },
            "clinical_disclaimer": "Experimental risk categorization for clinician decision-support only. Not an automated diagnosis.",
        }
