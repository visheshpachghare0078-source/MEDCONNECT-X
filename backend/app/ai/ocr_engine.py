"""Computer vision preprocessing and clinical laboratory value OCR parser."""

from __future__ import annotations

import io
import logging
import re
from statistics import median
from typing import Any

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

_RANGE_EXPR_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*[-–—]\s*\d+(?:[.,]\d+)?(?:\s*(?:g\s*/\s*d?l|mg\s*/\s*d?l|%|/cumm))?\b",
    re.IGNORECASE,
)
_COMP_REF_RE = re.compile(
    r"(?:\b(?:below|under|less\s+than|up\s*to|normal|ref(?:erence)?(?:\s*range)?)\s*:?|[<>]=?)\s*"
    r"\d+(?:[.,]\d+)?(?:\s*(?:g\s*/\s*d?l|mg\s*/\s*d?l|%|/cumm))?",
    re.IGNORECASE,
)


class ClinicalOCREngine:
    """Preprocess medical scans and parse lab tests, values, and reference ranges."""

    LAB_PATTERNS = [
        {
            "test_name": "Hemoglobin",
            "label": re.compile(r"\b(?:ha?emoglobin|hb)\b", re.IGNORECASE),
            "value": re.compile(
                r"(?:^|[^\w])([0-9]{1,2}(?:[.,][0-9]{1,2})?)\s*(?:g\s*/\s*d?l|gm\s*/\s*d?l)?\b",
                re.IGNORECASE,
            ),
            "unit": "g/dL",
            "ref_range": "13.0 - 17.0 g/dL",
        },
        {
            "test_name": "Fasting Blood Glucose",
            "label": re.compile(
                r"\b(?:fasting\s+(?:blood\s+)?glucose|(?:blood\s+)?glucose\s+fasting|fasting\s+sugar|fbs)\b",
                re.IGNORECASE,
            ),
            "value": re.compile(
                r"(?:^|[^\w])([0-9]{2,3}(?:[.,][0-9]{1,2})?)\s*(?:mg\s*/\s*d?l)?\b",
                re.IGNORECASE,
            ),
            "unit": "mg/dL",
            "ref_range": "70 - 100 mg/dL",
        },
        {
            "test_name": "HbA1c",
            "label": re.compile(
                r"\b(?:hb\s*[- ]?\s*a\s*[- ]?\s*[1il]\s*[- ]?\s*c|hba\s*[1il]\s*c|a1c|glycated\s+ha?emoglobin)\b",
                re.IGNORECASE,
            ),
            "value": re.compile(
                r"(?:^|[^\w])([0-9]{1,2}(?:[.,][0-9]{1,2})?)\s*%?",
                re.IGNORECASE,
            ),
            "unit": "%",
            "ref_range": "< 5.7 %",
        },
        {
            "test_name": "Platelet Count",
            "label": re.compile(
                r"\b(?:platelets?(?:\s+(?:count|cnt))?|plt(?:\s*(?:count|cnt))?)\b",
                re.IGNORECASE,
            ),
            "value": re.compile(
                r"(?:^|[^\w])([0-9]{2,3}(?:[, .][0-9]{3})+|[0-9]{5,7})\b",
                re.IGNORECASE,
            ),
            "unit": "/cumm",
            "ref_range": "150,000 - 450,000 /cumm",
        },
        {
            "test_name": "Serum Creatinine",
            "label": re.compile(r"\b(?:serum\s+)?creatinine\b", re.IGNORECASE),
            "value": re.compile(
                r"(?:^|[^\w])([0-9]{1,2}(?:[.,][0-9]{1,2})?)\s*(?:mg\s*/\s*d?l)?\b",
                re.IGNORECASE,
            ),
            "unit": "mg/dL",
            "ref_range": "0.7 - 1.3 mg/dL",
        },
        {
            "test_name": "Total Cholesterol",
            "label": re.compile(r"\b(?:total\s+)?cholesterol\b", re.IGNORECASE),
            "value": re.compile(
                r"(?:^|[^\w])([0-9]{2,3}(?:[.,][0-9]{1,2})?)\s*(?:mg\s*/\s*d?l)?\b",
                re.IGNORECASE,
            ),
            "unit": "mg/dL",
            "ref_range": "< 200 mg/dL",
        },
    ]

    @classmethod
    def enhance_image_for_ocr(cls, image_bytes: bytes) -> bytes:
        """Upscale small report images and apply CLAHE + Otsu thresholding for clean table OCR."""
        try:
            import cv2

            nparr = np.frombuffer(image_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None:
                return image_bytes

            height, width = img.shape[:2]
            longest_edge = max(height, width)
            if longest_edge > 2400:
                scale = 2400 / longest_edge
                img = cv2.resize(
                    img,
                    (max(1, int(width * scale)), max(1, int(height * scale))),
                    interpolation=cv2.INTER_AREA,
                )
            elif longest_edge < 1800:
                scale = min(3.0, 2000 / max(1, longest_edge))
                img = cv2.resize(
                    img,
                    (max(1, int(width * scale)), max(1, int(height * scale))),
                    interpolation=cv2.INTER_CUBIC,
                )

            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

            success, encoded_img = cv2.imencode(".png", binary)
            if success:
                return encoded_img.tobytes()
            return image_bytes
        except Exception:
            return image_bytes

    @staticmethod
    def reconstruct_rows_from_ocr_data(data: dict[str, list[Any]]) -> str:
        """Group OCR word boxes by vertical row center and sort left-to-right."""
        texts = data.get("text", [])
        lefts = data.get("left", [])
        tops = data.get("top", [])
        heights = data.get("height", [])

        words: list[tuple[float, int, int, str]] = []
        valid_heights: list[int] = []
        for idx, raw_word in enumerate(texts):
            token = str(raw_word).strip()
            if not token:
                continue
            top = int(tops[idx])
            height = max(1, int(heights[idx]))
            left = int(lefts[idx])
            valid_heights.append(height)
            words.append((top + height / 2.0, left, height, token))

        if not words:
            return ""

        row_tolerance = max(10.0, median(valid_heights) * 0.65)
        words.sort(key=lambda item: (item[0], item[1]))

        rows: list[list[tuple[float, int, str]]] = []
        for y_center, left, _height, token in words:
            if not rows:
                rows.append([(y_center, left, token)])
                continue
            current_row = rows[-1]
            row_y = sum(item[0] for item in current_row) / len(current_row)
            if abs(y_center - row_y) <= row_tolerance:
                current_row.append((y_center, left, token))
            else:
                rows.append([(y_center, left, token)])

        rendered_lines: list[str] = []
        for row in rows:
            row.sort(key=lambda item: item[1])
            rendered_lines.append(" ".join(item[2] for item in row))
        return "\n".join(rendered_lines)

    @classmethod
    def extract_text_from_bytes(cls, image_bytes: bytes) -> str:
        """Extract table-ordered text with Tesseract word bounding boxes."""
        enhanced = cls.enhance_image_for_ocr(image_bytes)
        try:
            import pytesseract

            image = Image.open(io.BytesIO(enhanced))
            data = pytesseract.image_to_data(
                image,
                config="--oem 3 --psm 6",
                output_type=pytesseract.Output.DICT,
            )
            reconstructed = cls.reconstruct_rows_from_ocr_data(data)
            if reconstructed.strip():
                return reconstructed
            return pytesseract.image_to_string(image, config="--oem 3 --psm 6")
        except Exception:
            logger.exception("Lab report OCR extraction failed")
            return ""

    @staticmethod
    def _strip_reference_ranges(text: str) -> str:
        """Remove reference range bounds so reference numbers are never mistaken for results."""
        cleaned = _RANGE_EXPR_RE.sub(" ", text)
        cleaned = _COMP_REF_RE.sub(" ", cleaned)
        return re.sub(r"\s+", " ", cleaned).strip()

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
                    joined = f"{line} {lines[index + 1]}"
                    joined_match = label_regex.search(joined)
                    if joined_match:
                        label_match = joined_match
                        result_source = joined
                        label_spans_next_line = True
                if not label_match:
                    continue

                result_text = cls._strip_reference_ranges(result_source[label_match.end():])
                value_match = value_regex.search(result_text)
                next_index = index + (2 if label_spans_next_line else 1)
                while not value_match and next_index < min(index + 3, len(lines)):
                    next_line = lines[next_index]
                    starts_another_test = any(
                        candidate["label"].search(next_line)
                        for candidate in cls.LAB_PATTERNS
                    )
                    if starts_another_test:
                        break
                    value_match = value_regex.search(cls._strip_reference_ranges(next_line))
                    next_index += 1

                if not value_match:
                    continue

                raw_num = value_match.group(1)
                if pattern["test_name"] == "Platelet Count":
                    value_str = re.sub(r"[, .](?=\d{3}(?:$|[, .]))", "", raw_num)
                else:
                    value_str = raw_num.replace(",", ".")

                try:
                    extracted.append(
                        {
                            "test_name": pattern["test_name"],
                            "measured_value": float(value_str),
                            "unit": pattern["unit"],
                            "reference_range": pattern["ref_range"],
                            "requires_doctor_verification": True,
                        }
                    )
                    break
                except ValueError:
                    continue

        return extracted
