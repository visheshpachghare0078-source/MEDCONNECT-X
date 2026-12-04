"""Evaluate approved request labels and optionally export a candidate model, never text."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    cohen_kappa_score,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.ml.request_category_data import REQUEST_CATEGORIES

REQUIRED_COLUMNS = {
    "example_id",
    "deidentified_text",
    "source_type",
    "approved_for_ml",
    "permitted_use",
    "reviewer_a_id",
    "reviewer_a_label",
    "reviewer_b_id",
    "reviewer_b_label",
    "adjudicator_id",
    "adjudicated_label",
    "split_group_key",
    "reason_code",
}
ALLOWED_LABELS = set(REQUEST_CATEGORIES)
ALLOWED_PERMITTED_USE = {"train_and_evaluation"}
ALLOWED_SOURCE_TYPES = {"synthetic", "approved_deidentified"}


def _new_model() -> Pipeline:
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer(lowercase=True, strip_accents="unicode", ngram_range=(1, 2), sublinear_tf=True)),
            ("classifier", LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42)),
        ]
    )


def _load_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames:
            raise ValueError("The input CSV must contain a header row.")
        missing = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing:
            raise ValueError(f"CSV is missing required columns: {', '.join(sorted(missing))}.")
        rows = list(reader)

    if not rows:
        raise ValueError("The input CSV has no labeled examples.")

    seen_ids: set[str] = set()
    source_types: set[str] = set()
    for row_number, row in enumerate(rows, start=2):
        example_id = row["example_id"].strip()
        if not example_id or example_id in seen_ids:
            raise ValueError(f"Row {row_number} has a missing or duplicate example_id.")
        seen_ids.add(example_id)

        source_type = row["source_type"].strip().lower()
        if source_type not in ALLOWED_SOURCE_TYPES:
            raise ValueError(f"Row {row_number} has an unsupported source_type.")
        source_types.add(source_type)

        if row["approved_for_ml"].strip().lower() not in {"true", "yes", "1"}:
            raise ValueError(f"Row {row_number} is not explicitly approved for ML use.")
        if row["permitted_use"].strip().lower() not in ALLOWED_PERMITTED_USE:
            raise ValueError(f"Row {row_number} is not approved for both training and evaluation use.")

        text = row["deidentified_text"].strip()
        group = row["split_group_key"].strip()
        reviewer_a = row["reviewer_a_id"].strip()
        reviewer_b = row["reviewer_b_id"].strip()
        labels = [row[key].strip() for key in ("reviewer_a_label", "reviewer_b_label", "adjudicated_label")]
        if len(text) < 4 or not group:
            raise ValueError(f"Row {row_number} is missing de-identified text or split_group_key.")
        if not reviewer_a or not reviewer_b or reviewer_a == reviewer_b:
            raise ValueError(f"Row {row_number} must have two distinct reviewer IDs.")
        if any(label not in ALLOWED_LABELS for label in labels):
            raise ValueError(f"Row {row_number} has a missing or unsupported human label.")
        if labels[0] != labels[1] and not row["reason_code"].strip():
            raise ValueError(f"Row {row_number} has reviewer disagreement but no adjudication reason code.")
        if labels[0] != labels[1] and not row["adjudicator_id"].strip():
            raise ValueError(f"Row {row_number} has reviewer disagreement but no adjudicator ID.")
        if labels[0] != labels[1] and row["adjudicator_id"].strip() in {reviewer_a, reviewer_b}:
            raise ValueError(f"Row {row_number} needs an adjudicator distinct from both reviewers.")
        if labels[0] == labels[1] and labels[2] != labels[0]:
            raise ValueError(f"Row {row_number} has an adjudicated label that conflicts with agreeing reviewers.")
    if len(source_types) != 1:
        raise ValueError("Keep synthetic and approved real examples in separate evaluation runs.")
    return rows


def _group_holdout(rows: list[dict[str, str]], test_size: float) -> tuple[list[int], list[int]]:
    labels = [row["adjudicated_label"].strip() for row in rows]
    groups = [row["split_group_key"].strip() for row in rows]
    all_labels = set(labels)
    group_count_by_label = {
        label: len({groups[index] for index, value in enumerate(labels) if value == label})
        for label in all_labels
    }
    if set(group_count_by_label) != ALLOWED_LABELS or min(group_count_by_label.values()) < 2:
        raise ValueError("Each category needs examples from at least two distinct groups for a grouped holdout.")

    splitter = GroupShuffleSplit(n_splits=200, test_size=test_size, random_state=42)
    for train_indices, test_indices in splitter.split(rows, labels, groups):
        if {labels[index] for index in train_indices} == ALLOWED_LABELS and {
            labels[index] for index in test_indices
        } == ALLOWED_LABELS:
            return list(train_indices), list(test_indices)
    raise ValueError(
        "Could not create a group-separated holdout containing every category. "
        "Collect more independently grouped, approved examples before evaluation."
    )


def evaluate(path: Path, *, test_size: float = 0.2, minimum_score: float = 0.42) -> dict[str, Any]:
    rows = _load_rows(path)
    source_type = rows[0]["source_type"].strip().lower()
    train_indices, test_indices = _group_holdout(rows, test_size)
    texts = [row["deidentified_text"].strip() for row in rows]
    labels = [row["adjudicated_label"].strip() for row in rows]
    groups = [row["split_group_key"].strip() for row in rows]
    label_order = sorted(ALLOWED_LABELS)
    reviewer_a_labels = [row["reviewer_a_label"].strip() for row in rows]
    reviewer_b_labels = [row["reviewer_b_label"].strip() for row in rows]
    agreement_count = sum(a == b for a, b in zip(reviewer_a_labels, reviewer_b_labels, strict=True))
    kappa = cohen_kappa_score(reviewer_a_labels, reviewer_b_labels, labels=label_order)

    model = _new_model()
    model.fit([texts[index] for index in train_indices], [labels[index] for index in train_indices])
    probabilities = model.predict_proba([texts[index] for index in test_indices])
    class_names = model.named_steps["classifier"].classes_
    predictions = [str(class_names[int(row.argmax())]) for row in probabilities]
    truth = [labels[index] for index in test_indices]
    scores = [float(row.max()) for row in probabilities]
    accepted = [index for index, score in enumerate(scores) if score >= minimum_score]
    accepted_accuracy = (
        sum(predictions[index] == truth[index] for index in accepted) / len(accepted)
        if accepted
        else None
    )

    return {
        "dataset_type": (
            "human_reviewed_synthetic_competition_demo"
            if source_type == "synthetic"
            else "approved_human_reviewed_deidentified"
        ),
        "dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "total_examples": len(rows),
        "training_examples": len(train_indices),
        "holdout_examples": len(test_indices),
        "training_groups": len({groups[index] for index in train_indices}),
        "holdout_groups": len({groups[index] for index in test_indices}),
        "group_overlap": False,
        "adjudicated_category_counts": {
            label: labels.count(label) for label in label_order
        },
        "reviewer_agreement": {
            "examples_agreed": agreement_count,
            "examples_total": len(rows),
            "percent_agreement": round(agreement_count / len(rows), 4),
            "cohen_kappa": round(float(kappa), 4) if math.isfinite(float(kappa)) else None,
        },
        "holdout_accuracy": round(float(accuracy_score(truth, predictions)), 4),
        "holdout_macro_f1": round(float(f1_score(truth, predictions, labels=label_order, average="macro", zero_division=0)), 4),
        "minimum_demo_score": minimum_score,
        "holdout_suggestion_coverage": round(len(accepted) / len(test_indices), 4),
        "accuracy_on_suggested_holdout_examples": round(accepted_accuracy, 4) if accepted_accuracy is not None else None,
        "abstained_holdout_examples": len(test_indices) - len(accepted),
        "per_category": classification_report(
            truth,
            predictions,
            labels=label_order,
            target_names=[REQUEST_CATEGORIES[label] for label in label_order],
            output_dict=True,
            zero_division=0,
        ),
        "confusion_matrix": confusion_matrix(truth, predictions, labels=label_order).tolist(),
        "label_order": label_order,
        "limitations": [
            "Text stays in memory and is not included in this report.",
            "This script cannot establish that a source was genuinely approved or fully de-identified; the dataset owner must verify both.",
            "A single group holdout is preliminary evidence, not production validation.",
            "The 0.42 score threshold came from synthetic development data and must be reviewed on approved evaluation data.",
            "Synthetic competition results are not evidence of real-world performance.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Approved CSV kept in secure storage, not in Git.")
    parser.add_argument("--report-output", type=Path, help="Optional path for a metrics-only JSON report.")
    parser.add_argument(
        "--candidate-model-output",
        type=Path,
        help="Optional secure path for a candidate joblib model; never points into the repository.",
    )
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--minimum-score", type=float, default=0.42)
    args = parser.parse_args()
    if not 0.1 <= args.test_size <= 0.5:
        parser.error("--test-size must be between 0.1 and 0.5.")
    if not 0.0 <= args.minimum_score <= 1.0:
        parser.error("--minimum-score must be between 0 and 1.")

    try:
        report = evaluate(args.input, test_size=args.test_size, minimum_score=args.minimum_score)
        if args.candidate_model_output:
            candidate_path = args.candidate_model_output.resolve()
            if candidate_path.is_relative_to(ROOT):
                raise ValueError("Keep model artifacts outside the repository in approved secure storage.")
            rows = _load_rows(args.input)
            candidate = _new_model().fit(
                [row["deidentified_text"].strip() for row in rows],
                [row["adjudicated_label"].strip() for row in rows],
            )
            dataset_hash = report["dataset_sha256"]
            joblib.dump(
                {
                    "model_version": f"request-category-logreg-{rows[0]['source_type'].strip().lower()}-{dataset_hash[:12]}",
                    "dataset_sha256": dataset_hash,
                    "training_examples": len(rows),
                    "labels": sorted(ALLOWED_LABELS),
                    "model": candidate,
                },
                candidate_path,
            )
    except (OSError, ValueError, UnicodeError) as error:
        print(f"Evaluation stopped: {error}", file=sys.stderr)
        return 2
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.report_output:
        args.report_output.write_text(rendered, encoding="utf-8")
        print(f"Wrote metrics-only report: {args.report_output}")
    else:
        print(rendered, end="")
    if args.candidate_model_output:
        print(f"Wrote candidate model artifact: {args.candidate_model_output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
