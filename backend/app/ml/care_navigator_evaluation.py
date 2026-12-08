"""Offline evaluation for volunteer-authored, non-sensitive Care Navigator prompts.

This utility reports aggregate metrics only. It does not save or print prompt text,
change training data, or tune the model threshold.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path
from typing import Sequence

from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from app.ai.care_navigator import CARE_GUIDES, retrieve_care_guides
from app.ml.care_navigator_intent_classifier import (
    CareNavigatorIntentClassifier,
    MINIMUM_INTENT_MARGIN,
    MODEL_VERSION,
    OUT_OF_SCOPE_INTENT,
)
from app.ml.care_navigator_intent_data import (
    CALIBRATION_EXAMPLES,
    DEVELOPMENT_EXAMPLES,
    EVALUATION_EXAMPLES,
    TRAINING_EXAMPLES,
)


GUIDE_LABELS = tuple(guide.key for guide in CARE_GUIDES)
LABELS = (*GUIDE_LABELS, OUT_OF_SCOPE_INTENT)
_NORMALIZE_WHITESPACE = re.compile(r"\s+")


def _normalized(text: str) -> str:
    return _NORMALIZE_WHITESPACE.sub(" ", text.casefold()).strip()


def _format_rate(numerator: int, denominator: int) -> str:
    if denominator == 0:
        return "no examples"
    return f"{numerator}/{denominator} ({numerator / denominator:.1%})"


def _load_rows(path: Path) -> list[tuple[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required_fields = {"question", "expected_guide"}
        if reader.fieldnames is None or not required_fields.issubset(reader.fieldnames):
            raise ValueError("CSV must have question and expected_guide columns.")

        rows: list[tuple[str, str]] = []
        for row_number, row in enumerate(reader, start=2):
            question = (row.get("question") or "").strip()
            expected = (row.get("expected_guide") or "").strip()
            if not question:
                raise ValueError(f"CSV row {row_number} has an empty question.")
            if expected not in LABELS:
                raise ValueError(
                    f"CSV row {row_number} has an unknown expected_guide label."
                )
            rows.append((question, expected))

    if not rows:
        raise ValueError("CSV contains no evaluation rows.")
    return rows


def evaluate(rows: Sequence[tuple[str, str]]) -> dict[str, object]:
    """Score a separate prompt set without returning any prompt text."""
    seen: set[str] = set()
    for question, _ in rows:
        key = _normalized(question)
        if key in seen:
            raise ValueError("Evaluation CSV contains duplicate questions.")
        seen.add(key)

    existing_sets = (
        TRAINING_EXAMPLES,
        CALIBRATION_EXAMPLES,
        DEVELOPMENT_EXAMPLES,
        EVALUATION_EXAMPLES,
    )
    existing_questions = {
        _normalized(question)
        for examples in existing_sets
        for question, _ in examples
    }
    if seen & existing_questions:
        raise ValueError(
            "Evaluation CSV overlaps an existing synthetic dataset; use fresh wording."
        )

    expected_labels: list[str] = []
    router_primary_predictions: list[str] = []
    router_hits: list[bool] = []
    model_top1_correct = 0
    in_scope_expected = 0
    direct_guide_predictions = 0
    direct_guide_correct = 0
    out_of_scope_total = 0
    out_of_scope_false_guides = 0

    for question, expected in rows:
        prediction = CareNavigatorIntentClassifier.classify(question)
        guides = retrieve_care_guides(question, limit=2, use_intent_model=True)
        returned_keys = [guide.key for guide in guides]
        primary = returned_keys[0] if returned_keys else OUT_OF_SCOPE_INTENT

        expected_labels.append(expected)
        router_primary_predictions.append(primary)
        if prediction["top_intent"] == expected:
            model_top1_correct += 1
        router_hits.append(
            (expected == OUT_OF_SCOPE_INTENT and not returned_keys)
            or (expected in GUIDE_LABELS and expected in returned_keys)
        )

        if expected in GUIDE_LABELS:
            in_scope_expected += 1
            if prediction["intent"] in GUIDE_LABELS:
                direct_guide_predictions += 1
                if prediction["intent"] == expected:
                    direct_guide_correct += 1
        else:
            out_of_scope_total += 1
            if returned_keys:
                out_of_scope_false_guides += 1

    total = len(rows)
    in_scope_coverage = (
        direct_guide_predictions / in_scope_expected if in_scope_expected else 0.0
    )
    selective_accuracy = (
        direct_guide_correct / direct_guide_predictions
        if direct_guide_predictions
        else 0.0
    )
    precision, recall, f1, _ = precision_recall_fscore_support(
        expected_labels,
        router_primary_predictions,
        labels=list(LABELS),
        average="macro",
        zero_division=0,
    )
    matrix = confusion_matrix(
        expected_labels,
        router_primary_predictions,
        labels=list(LABELS),
    )

    return {
        "model_version": MODEL_VERSION,
        "minimum_intent_margin": MINIMUM_INTENT_MARGIN,
        "sample_size": total,
        "model_top1_correct": model_top1_correct,
        "model_top1_accuracy": round(model_top1_correct / total, 4),
        "router_hits": sum(router_hits),
        "router_hit_rate": round(sum(router_hits) / total, 4),
        "router_primary_macro_precision": round(float(precision), 4),
        "router_primary_macro_recall": round(float(recall), 4),
        "router_primary_macro_f1": round(float(f1), 4),
        "in_scope_sample_size": in_scope_expected,
        "in_scope_direct_routes": direct_guide_predictions,
        "in_scope_direct_correct": direct_guide_correct,
        "in_scope_model_coverage": round(in_scope_coverage, 4),
        "in_scope_model_selective_accuracy": round(selective_accuracy, 4),
        "out_of_scope_sample_size": out_of_scope_total,
        "out_of_scope_false_guides": out_of_scope_false_guides,
        "out_of_scope_false_guide_rate": round(
            out_of_scope_false_guides / out_of_scope_total
            if out_of_scope_total
            else 0.0,
            4,
        ),
        "labels": list(LABELS),
        "router_primary_confusion_matrix": matrix.tolist(),
        "note": (
            "Aggregate results only; synthetic volunteer prompts are not a "
            "representative real-world or clinical validation set."
        ),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate Care Navigator routing on a separate CSV of invented prompts."
    )
    parser.add_argument("csv_path", type=Path, help="CSV with question,expected_guide columns")
    args = parser.parse_args(argv)

    try:
        metrics = evaluate(_load_rows(args.csv_path))
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        print(f"Evaluation stopped: {exc}", file=sys.stderr)
        return 2

    print(f"Model: {metrics['model_version']}")
    print(f"Minimum decision margin: {metrics['minimum_intent_margin']}")
    print(f"Volunteer prompt sample size: {metrics['sample_size']}")
    print(
        "Classifier top-intent accuracy: "
        f"{_format_rate(metrics['model_top1_correct'], metrics['sample_size'])}"
    )
    print(
        "Router hit rate (expected guide present / no guide as expected): "
        f"{_format_rate(metrics['router_hits'], metrics['sample_size'])}"
    )
    print(f"Primary router macro F1: {metrics['router_primary_macro_f1']:.3f}")
    print(
        "In-scope direct-model coverage: "
        f"{_format_rate(metrics['in_scope_direct_routes'], metrics['in_scope_sample_size'])}"
    )
    print(
        "Accuracy among direct in-scope model routes: "
        f"{_format_rate(metrics['in_scope_direct_correct'], metrics['in_scope_direct_routes'])}"
    )
    print(
        "Out-of-scope false-guide rate: "
        f"{_format_rate(metrics['out_of_scope_false_guides'], metrics['out_of_scope_sample_size'])}"
    )
    print("Primary router confusion matrix (rows=expected, columns=predicted):")
    print("labels:", ", ".join(LABELS))
    for row in metrics["router_primary_confusion_matrix"]:
        print(" ".join(str(value) for value in row))
    print(metrics["note"])
    print("Question text is not printed or saved by this evaluator.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
