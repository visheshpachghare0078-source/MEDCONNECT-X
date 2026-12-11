"""Computer vision preprocessing and clinical laboratory value OCR parser."""

from __future__ import annotations

import io
import re
from typing import Any

import numpy as np
from PIL import Image


class ClinicalOCREngine:
    """Preprocess medical scans and parse lab tests, values, and reference ranges."""

    # Common blood and clinical laboratory panels
    LAB_PATTERNS = [
        # Hemoglobin (Hb): e.g., "Hemoglobin 14.2 g/dL (13.0 - 17.0)"
        {
            "test_name": "Hemoglobin",
            "regex": re.compile(r"(?:hemoglobin|hb)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?)\s*(g/dl|gm/dl)?", re.IGNORECASE),
            "unit": "g/dL",
            "ref_range": "13.0 - 17.0 g/dL"
        },
        # Fasting Blood Sugar / Glucose
        {
            "test_name": "Fasting Blood Glucose",
            "regex": re.compile(r"(?:fasting\s+(?:blood\s+)?glucose|glucose(?:\s+fasting)?|fasting\s*sugar|fbs)\s*[:\-]?\s*(\d{2,3}(?:\.\d{1,2})?)\s*(mg/dl)?", re.IGNORECASE),
            "unit": "mg/dL",
            "ref_range": "70 - 100 mg/dL"
        },
        # HbA1c
        {
            "test_name": "HbA1c",
            "regex": re.compile(r"(?:hba1c|glycated\s*hemoglobin)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?)\s*%", re.IGNORECASE),
            "unit": "%",
            "ref_range": "< 5.7 %"
        },
        # Platelets
        {
            "test_name": "Platelet Count",
            "regex": re.compile(r"(?:platelet|platelets)\s*[:\-]?\s*(\d{2,6})\s*(?:lakhs?|k/cumm|/cumm)?", re.IGNORECASE),
            "unit": "/cumm",
            "ref_range": "150,000 - 450,000 /cumm"
        },
        # Serum Creatinine
        {
            "test_name": "Serum Creatinine",
            "regex": re.compile(r"(?:creatinine|serum\s*creat)\s*[:\-]?\s*(\d(?:\.\d{1,2})?)\s*(mg/dl)?", re.IGNORECASE),
            "unit": "mg/dL",
            "ref_range": "0.7 - 1.3 mg/dL"
        },
        # Total Cholesterol
        {
            "test_name": "Total Cholesterol",
            "regex": re.compile(r"(?:cholesterol|total\s*chol)\s*[:\-]?\s*(\d{2,3})\s*(mg/dl)?", re.IGNORECASE),
            "unit": "mg/dL",
            "ref_range": "< 200 mg/dL"
        }
    ]

    @classmethod
    def enhance_image_for_ocr(cls, image_bytes: bytes) -> bytes:
        """Apply OpenCV grayscale and adaptive thresholding for high OCR contrast."""
        try:
            import cv2

            nparr = np.frombuffer(image_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None:
                return image_bytes

            # Keep OCR work bounded for very large camera images while
            # enlarging small messaging-app images enough to read table text.
            height, width = img.shape[:2]
            longest_edge = max(height, width)
            if longest_edge > 2400:
                scale = 2400 / longest_edge
                img = cv2.resize(
                    img,
                    (max(1, int(width * scale)), max(1, int(height * scale))),
                    interpolation=cv2.INTER_AREA,
                )
            elif longest_edge < 1200:
                img = cv2.resize(
                    img,
                    (width * 2, height * 2),
                    interpolation=cv2.INTER_CUBIC,
                )

            # Grayscale conversion and local contrast enhancement
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
            # Light denoising before adaptive thresholding
            blurred = cv2.GaussianBlur(gray, (3, 3), 0)
            # Adaptive thresholding
            thresh = cv2.adaptiveThreshold(
                blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
            )
            # Encode back to PNG buffer
            success, encoded_img = cv2.imencode(".png", thresh)
            if success:
                return encoded_img.tobytes()
            return image_bytes
        except Exception:
            return image_bytes

    @classmethod
    def extract_text_from_bytes(cls, image_bytes: bytes) -> str:
        """Run OCR extraction using pytesseract with fallback to PIL representation."""
        enhanced = cls.enhance_image_for_ocr(image_bytes)
        try:
            import pytesseract

            image = Image.open(io.BytesIO(enhanced))
            return pytesseract.image_to_string(image, config="--oem 3 --psm 6")
        except Exception:
            # Keep errors out of the client response but retain them in Render
            # logs to make missing binaries/configuration diagnosable.
            import logging

            logging.getLogger(__name__).exception("Lab report OCR extraction failed")
            return ""

    @classmethod
    def parse_lab_values(cls, raw_text: str) -> list[dict[str, Any]]:
        """Identify laboratory test values, units, and clinical reference ranges."""
        extracted: list[dict[str, Any]] = []

        for pattern in cls.LAB_PATTERNS:
            match = pattern["regex"].search(raw_text)
            if match:
                value_str = match.group(1)
                try:
                    val = float(value_str)
                    extracted.append({
                        "test_name": pattern["test_name"],
                        "measured_value": val,
                        "unit": pattern["unit"],
                        "reference_range": pattern["ref_range"],
                        "requires_doctor_verification": True,
                    })
                except ValueError:
                    continue

        return extracted
