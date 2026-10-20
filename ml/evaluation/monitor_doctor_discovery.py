"""Fail-closed drift check for the synthetic doctor-name retrieval benchmark."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from evaluate_doctor_discovery import DEFAULT_DATASET, evaluate

DEFAULT_BASELINE = Path(__file__).with_name(
    "doctor_discovery_synthetic_v1.report.json"
)


def _drift_paths(
    baseline: dict[str, Any], current: dict[str, Any]
) -> list[str]:
    paths = []
    for key in (
        "benchmark_id",
        "data_type",
        "model_version",
        "dataset_sha256",
        "ranker_source_sha256",
        "metrics",
        "slice_metrics",
    ):
        if baseline.get(key) != current.get(key):
            paths.append(key)
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    args = parser.parse_args()
    baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    current = evaluate(args.dataset, cutoff=baseline["cutoff"])
    drift = _drift_paths(baseline, current)
    result = {
        "check": "synthetic_doctor_name_retrieval_drift",
        "data_type": current["data_type"],
        "status": "review_required" if drift else "unchanged",
        "changed_fields": drift,
        "metrics": current["metrics"],
        "limitations": [
            "This check uses only the committed synthetic benchmark.",
            "It is not production monitoring or evidence of real-world quality.",
            "A drift signal requires human review; the check never changes traffic or data.",
        ],
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    if drift:
        sys.exit(1)


if __name__ == "__main__":
    main()
