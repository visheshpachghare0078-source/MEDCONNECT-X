"""Hybrid suggestion helper for non-clinical patient support categories.

Explicit app-support phrases are matched first; other text is handled by a
classifier fitted from hand-authored synthetic examples. Classifier scores are
not calibrated probabilities. Validate with representative approved data
before relying on these suggestions for real request routing.
"""

from __future__ import annotations

from functools import lru_cache
import re
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from app.ml.request_category_data import REQUEST_CATEGORIES, REQUEST_CATEGORY_EXAMPLES


MODEL_VERSION = "request-category-tfidf-logreg-synthetic-v2"
MINIMUM_SCORE = 0.42

# Recognize a few explicit app-support intents before asking the small demo
# classifier to generalize. These are coordination phrases, not clinical rules.
# If multiple categories match, defer to the model and keep its abstain behavior.
_EXPLICIT_INTENTS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "prescription_records",
        re.compile(r"\b(prescription|prescription record|prescription history)\b", re.I),
    ),
    (
        "appointment_change",
        re.compile(
            r"\b(book|booking|schedule|scheduling|reschedule|cancel|move|change|"
            r"another time|new time|available times?)\b.*\b(appointment|visit|consultation|doctor)\b"
            r"|\b(appointment|visit|consultation)\b.*\b(book|booking|schedule|reschedule|"
            r"cancel|move|change|another time|new time)\b",
            re.I,
        ),
    ),
    (
        "records_documents",
        re.compile(
            r"\b(record|records|report|document|pdf|file|scan|test result|lab result)\b",
            re.I,
        ),
    ),
    (
        "account_connection",
        re.compile(r"\b(account|sign in|login|password|profile|connection request)\b", re.I),
    ),
)


@lru_cache(maxsize=1)
def _trained_model() -> Pipeline:
    model = Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    lowercase=True,
                    strip_accents="unicode",
                    ngram_range=(1, 2),
                    sublinear_tf=True,
                ),
            ),
            (
                "classifier",
                LogisticRegression(
                    class_weight="balanced",
                    max_iter=1000,
                    random_state=42,
                ),
            ),
        ]
    )
    texts, labels = zip(*REQUEST_CATEGORY_EXAMPLES, strict=True)
    return model.fit(list(texts), list(labels))


class RequestCategoryClassifier:
    """Suggest a category for one non-clinical support request."""

    @staticmethod
    def classify(text: str) -> dict[str, Any]:
        model = _trained_model()
        probabilities = model.predict_proba([text])[0]
        classes = model.named_steps["classifier"].classes_
        best_index = int(probabilities.argmax())
        score = float(probabilities[best_index])

        explicit_matches = [
            category
            for category, pattern in _EXPLICIT_INTENTS
            if pattern.search(text)
        ]
        if len(explicit_matches) == 1:
            category = explicit_matches[0]
            suggestion_source = "explicit_support_phrase"
        elif score >= MINIMUM_SCORE:
            category = str(classes[best_index])
            suggestion_source = "ml_classifier"
        else:
            category = None
            suggestion_source = None

        return {
            "category": category,
            "category_label": REQUEST_CATEGORIES.get(category) if category else None,
            "score": round(score, 4),
            "suggestion_source": suggestion_source,
            "needs_human_selection": category is None,
            "model_version": MODEL_VERSION,
            "training_data_type": "synthetic_hand_authored",
            "notice": (
                "Demo suggestion for non-clinical coordination requests only. "
                "The score is not a calibrated probability. Confirm the category "
                "yourself; this model does not diagnose, assess urgency, or submit a request."
            ),
        }
