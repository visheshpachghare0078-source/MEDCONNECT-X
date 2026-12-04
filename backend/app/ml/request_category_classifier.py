"""Demo classifier for non-clinical patient support request categories.

The current model is fitted from hand-authored synthetic examples. Its scores
are lexical model scores, not calibrated probabilities of being correct.
Replace the training examples and validate on approved, representative data
before using this for real request routing.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from app.ml.request_category_data import REQUEST_CATEGORIES, REQUEST_CATEGORY_EXAMPLES


MODEL_VERSION = "request-category-tfidf-logreg-synthetic-v1"
MINIMUM_SCORE = 0.42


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
        category = str(classes[best_index]) if score >= MINIMUM_SCORE else None

        return {
            "category": category,
            "category_label": REQUEST_CATEGORIES.get(category) if category else None,
            "score": round(score, 4),
            "needs_human_selection": category is None,
            "model_version": MODEL_VERSION,
            "training_data_type": "synthetic_hand_authored",
            "notice": (
                "Demo suggestion for non-clinical coordination requests only. "
                "The score is not a calibrated probability. Confirm the category "
                "yourself; this model does not diagnose, assess urgency, or submit a request."
            ),
        }
