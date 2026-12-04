"""Evaluate the synthetic request-category classifier on held-out examples."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from app.ml.request_category_data import (
    REQUEST_CATEGORIES,
    REQUEST_CATEGORY_EXAMPLES,
    SYNTHETIC_EVALUATION_EXAMPLES,
)
from app.ml.request_category_classifier import MINIMUM_SCORE, MODEL_VERSION


def evaluate() -> dict[str, object]:
    train_texts, train_labels = zip(*REQUEST_CATEGORY_EXAMPLES, strict=True)
    test_texts, test_labels = zip(*SYNTHETIC_EVALUATION_EXAMPLES, strict=True)
    model = Pipeline(
        [
            ("tfidf", TfidfVectorizer(lowercase=True, strip_accents="unicode", ngram_range=(1, 2), sublinear_tf=True)),
            ("classifier", LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42)),
        ]
    ).fit(list(train_texts), list(train_labels))
    probabilities = model.predict_proba(list(test_texts))
    class_names = model.named_steps["classifier"].classes_
    predicted = [str(class_names[int(row.argmax())]) for row in probabilities]
    scores = [float(row.max()) for row in probabilities]
    accepted = [i for i, score in enumerate(scores) if score >= MINIMUM_SCORE]
    accepted_accuracy = (
        sum(predicted[i] == test_labels[i] for i in accepted) / len(accepted)
        if accepted
        else None
    )
    labels = list(REQUEST_CATEGORIES)
    return {
        "model_version": MODEL_VERSION,
        "dataset_type": "hand_authored_synthetic_demo_only",
        "training_examples": len(train_texts),
        "held_out_examples": len(test_texts),
        "accuracy": round(float(accuracy_score(test_labels, predicted)), 4),
        "macro_f1": round(float(f1_score(test_labels, predicted, labels=labels, average="macro", zero_division=0)), 4),
        "minimum_demo_score_for_suggestion": MINIMUM_SCORE,
        "suggestion_coverage": round(len(accepted) / len(test_texts), 4),
        "suggestion_accuracy_on_covered_examples": round(accepted_accuracy, 4) if accepted_accuracy is not None else None,
        "abstained_examples": len(test_texts) - len(accepted),
        "per_category": classification_report(
            test_labels,
            predicted,
            labels=labels,
            target_names=[REQUEST_CATEGORIES[label] for label in labels],
            output_dict=True,
            zero_division=0,
        ),
        "confusion_matrix": confusion_matrix(test_labels, predicted, labels=labels).tolist(),
        "label_order": labels,
        "caveat": (
            "These results measure behavior only on hand-written synthetic examples. "
            "They are not real-world accuracy evidence and do not justify automatic routing."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, sort_keys=True))
