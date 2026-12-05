"""Synthetic-data intent classifier for non-clinical app-help questions."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from app.ml.care_navigator_intent_data import TRAINING_EXAMPLES


MODEL_VERSION = "care-navigator-intent-char-tfidf-linearsvc-synthetic-v1"
OUT_OF_SCOPE_INTENT = "out_of_scope"
# Calibrated on a separate synthetic calibration set. This is a decision
# margin, not a probability that the prediction is correct.
MINIMUM_INTENT_MARGIN = 0.15


@lru_cache(maxsize=1)
def _trained_model() -> Pipeline:
    model = Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(2, 5),
                    lowercase=True,
                    strip_accents="unicode",
                    sublinear_tf=True,
                ),
            ),
            (
                "classifier",
                LinearSVC(class_weight="balanced", random_state=42),
            ),
        ]
    )
    texts, labels = zip(*TRAINING_EXAMPLES, strict=True)
    return model.fit(list(texts), list(labels))


class CareNavigatorIntentClassifier:
    """Select an approved app-help guide or abstain for an uncertain query."""

    @staticmethod
    def classify(text: str) -> dict[str, Any]:
        query = text.strip()
        if not query:
            return {
                "intent": None,
                "top_intent": None,
                "decision_margin": 0.0,
                "abstained": True,
                "model_version": MODEL_VERSION,
            }

        model = _trained_model()
        features = model.named_steps["tfidf"].transform([query])
        if features.nnz == 0:
            return {
                "intent": None,
                "top_intent": None,
                "decision_margin": 0.0,
                "abstained": True,
                "model_version": MODEL_VERSION,
            }

        scores = model.decision_function([query])[0]
        classes = model.named_steps["classifier"].classes_
        best_index = int(scores.argmax())
        margin = float(scores[best_index])
        top_intent = str(classes[best_index])
        intent = top_intent if margin >= MINIMUM_INTENT_MARGIN else None
        return {
            "intent": intent,
            "top_intent": top_intent,
            "decision_margin": round(margin, 4),
            "abstained": intent is None,
            "model_version": MODEL_VERSION,
        }
