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
        {
            "test_name": "Hemoglobin",
            "label": re.compile(r"\b(?:ha?emoglobin|hb)\b", re.IGNORECASE),
            "value": re.compile(r"(?:^|[^\w])([0-9]{1,2}(?:[.,][0-9]{1,2})?)\s*(?:g\s*/\s*d?l|gm\s*/\s*d?l)?", re.IGNORECASE),
            "unit": "g/dL",
            "ref_range": "13.0 - 17.0 g/dL"
        },
        {
            "test_name": "Fasting Blood Glucose",
            "label": re.compile(r"\b(?:fasting\s+(?:blood\s+)?glucose|(?:blood\s+)?glucose\s+fasting|fasting\s+sugar|fbs)\b", re.IGNORECASE),
            "value": re.compile(r"(?:^|[^\w])([0-9]{2,3}(?:[.,][0-9]{1,2})?)\s*(?:mg\s*/\s*d?l)?", re.IGNORECASE),
            "unit": "mg/dL",
            "ref_range": "70 - 100 mg/dL"
        },
        {
            "test_name": "HbA1c",
            # OCR commonly confuses the digit 1 with I/l or separates the token.
            "label": re.compile(r"\b(?:hb\s*[- ]?\s*a\s*[- ]?\s*[1il]\s*[- ]?\s*c|hba\s*[1il]\s*c|glycated\s+ha?emoglobin)\b", re.IGNORECASE),
            "value": re.compile(r"(?:^|[^\w])([0-9]{1,2}(?:[.,][0-9]{1,2})?)\s*%?", re.IGNORECASE),
            "unit": "%",
            "ref_range": "< 5.7 %"
        },
        {
            "test_name": "Platelet Count",
            "label": re.compile(r"\b(?:platelets?(?:\s+(?:count|cnt))?|plt(?:\s*(?:count|cnt))?)\b", re.IGNORECASE),
            "value": re.compile(r"(?:^|[^\w])([0-9]{2,3}(?:[, .]?[0-9]{3})?|[0-9]{4,7})\b", re.IGNORECASE),
            "unit": "/cumm",
            "ref_range": "150,000 - 450,000 /cumm"
        },
        {
            "test_name": "Serum Creatinine",
            "label": re.compile(r"\b(?:serum\s+)?creatinine\b", re.IGNORECASE),
            "value": re.compile(r"(?:^|[^\w])([0-9]{1,2}(?:[.,][0-9]{1,2})?)\s*(?:mg\s*/\s*d?l)?", re.IGNORECASE),
            "unit": "mg/dL",
            "ref_range": "0.7 - 1.3 mg/dL"
        },
        {
            "test_name": "Total Cholesterol",
            "label": re.compile(r"\b(?:total\s+)?cholesterol\b", re.IGNORECASE),
            "value": re.compile(r"(?:^|[^\w])([0-9]{2,3})\s*(?:mg\s*/\s*d?l)?", re.IGNORECASE),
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
        """Read OCR words and rebuild visual rows so table columns stay aligned."""
        enhanced = cls.enhance_image_for_ocr(image_bytes)
        try:
            import pytesseract

            image = Image.open(io.BytesIO(enhanced))
            config = "--oem 3 --psm 6"
            data = pytesseract.image_to_data(
                image,
                config=config,
                output_type=pytesseract.Output.DICT,
            )
            words: list[tuple[float, int, int, str]] = []
            for index, text in enumerate(data.get("text", [])):
                text = str(text).strip()
                if not text:
                    continue
                try:
                    confidence = float(data["conf"][index])
                    left = int(data["left"][index])
                    top = int(data["top"][index])
                    height = int(data["height"][index])
                except (KeyError, IndexError, TypeError, ValueError):
                    continue
                if confidence < 0:
                    continue
                words.append((top + height / 2, left, height, text))

            if not words:
                return pytesseract.image_to_string(image, config=config)

            # Tesseract's plain-text output can serialize table columns
            # separately. Group word boxes by vertical position, then order
            # each row left-to-right to preserve test/result relationships.
            typical_height = sorted(word[2] for word in words)[len(words) // 2]
            row_tolerance = max(6, typical_height * 0.65)
            rows: list[dict[str, Any]] = []
            for center_y, left, _, text in sorted(words):
                row = next(
                    (
                        candidate
                        for candidate in reversed(rows)
                        if abs(center_y - candidate["center_y"]) <= row_tolerance
                    ),
                    None,
                )
                if row is None:
                    rows.append({
                        "center_y": center_y,
                        "center_y_sum": center_y,
                        "word_count": 1,
                        "words": [(left, text)],
                    })
                else:
                    row["words"].append((left, text))
                    row["center_y_sum"] += center_y
                    row["word_count"] += 1
                    row["center_y"] = row["center_y_sum"] / row["word_count"]

            return "\n".join(
                " ".join(text for _, text in sorted(row["words"]))
                for row in sorted(rows, key=lambda item: item["center_y"])
            )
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
        lines = [re.sub(r"\s+", " ", line).strip() for line in raw_text.splitlines()]
        lines = [line for line in lines if line]

        for pattern in cls.LAB_PATTERNS:
            label_regex = pattern["label"]
            value_regex = pattern["value"]
            for index, line in enumerate(lines):
                label_match = label_regex.search(line)
                result_source = line
                label_spans_next_line = False
                if not label_match and index + 1 < len(lines):
                    # OCR can split short labels such as "HbA1c" between lines.
                    joined = f"{line} {lines[index + 1]}"
                    joined_match = label_regex.search(joined)
                    if joined_match:
                        label_match = joined_match
                        result_source = joined
                        label_spans_next_line = True
                if not label_match:
                    continue

                # Results usually follow the label on the same row. Some OCR
                # layouts place a small header or unit on a separate line, so
                # look ahead briefly, stopping as soon as another test begins.
                result_text = result_source[label_match.end():]
                value_match = value_regex.search(result_text)
                next_index = index + (2 if label_spans_next_line else 1)
                while not value_match and next_index < min(index + 4, len(lines)):
                    next_line = lines[next_index]
                    starts_another_test = any(
                        candidate["label"].search(next_line)
                        for candidate in cls.LAB_PATTERNS
                    )
                    if starts_another_test:
                        break
                    value_match = value_regex.search(next_line)
                    next_index += 1

                if not value_match:
                    continue

                value_str = value_match.group(1).replace(",", ".")
                # Platelet counts may use comma, space, or period thousands
                # separators (for example, 250,000 or 250.000).
                if pattern["test_name"] == "Platelet Count":
                    value_str = re.sub(r"[, .](?=\d{3}$)", "", value_match.group(1))
                try:
                    extracted.append({
                        "test_name": pattern["test_name"],
                        "measured_value": float(value_str),
                        "unit": pattern["unit"],
                        "reference_range": pattern["ref_range"],
                        "requires_doctor_verification": True,
                    })
                    break
                except ValueError:
                    continue

        return extracted
