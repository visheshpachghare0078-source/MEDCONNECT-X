"""Dataset schema validation and numeric feature drift monitor for MEDCONNECT-X ML."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

ML_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DISCOVERY_DATASET = ML_ROOT / "evaluation" / "doctor_discovery_queries.v1.json"
DEFAULT_ROUTING_CSV = ML_ROOT / "datasets" / "request-routing-competition-review.csv"

REQUIRED_ROUTING_COLUMNS = {
    "example_id",
    "deidentified_text",
    "source_type",
    "approved_for_ml",
    "permitted_use",
    "split_group_key",
}


def validate_doctor_discovery_dataset(path: Path) -> dict[str, Any]:
    """Validate structure and non-empty queries in the doctor discovery dataset."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    queries = payload.get("queries", [])
    if not isinstance(queries, list) or not queries:
        raise ValueError(f"Doctor discovery dataset {path} has no queries.")
    missing_fields = 0
    for item in queries:
        if not item.get("query") or not isinstance(item.get("relevant_ids"), list):
            missing_fields += 1
    return {
        "dataset": str(path.name),
        "query_count": len(queries),
        "missing_fields": missing_fields,
        "valid": missing_fields == 0,
    }


def validate_request_routing_csv(path: Path) -> dict[str, Any]:
    """Validate required columns, approval flags, and group keys in routing CSV."""
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = set(reader.fieldnames or [])
        missing_cols = sorted(REQUIRED_ROUTING_COLUMNS - columns)
        if missing_cols:
            raise ValueError(f"Missing required columns in {path}: {missing_cols}")

        rows = list(reader)
        if not rows:
            raise ValueError(f"Routing dataset {path} is empty.")

        unapproved = sum(1 for r in rows if r.get("approved_for_ml", "").lower() != "true")
        missing_group = sum(1 for r in rows if not (r.get("split_group_key") or "").strip())
        missing_text = sum(1 for r in rows if not (r.get("deidentified_text") or "").strip())

    return {
        "dataset": str(path.name),
        "row_count": len(rows),
        "unapproved_rows": unapproved,
        "missing_group_keys": missing_group,
        "missing_text": missing_text,
        "valid": missing_group == 0 and missing_text == 0,
    }


def compute_numeric_feature_drift(
    baseline: list[float],
    current: list[float],
    *,
    z_threshold: float = 2.0,
) -> dict[str, Any]:
    """Compare mean shift in standard deviations between baseline and current cohorts."""
    if len(baseline) < 2 or len(current) < 2:
        raise ValueError("Both baseline and current samples require at least 2 values.")

    base_mean = sum(baseline) / len(baseline)
    base_var = sum((x - base_mean) ** 2 for x in baseline) / (len(baseline) - 1)
    base_std = math.sqrt(base_var)
    curr_mean = sum(current) / len(current)

    if base_std == 0.0:
        z_shift = 0.0 if curr_mean == base_mean else float("inf")
    else:
        z_shift = abs(curr_mean - base_mean) / base_std

    return {
        "baseline_mean": round(base_mean, 4),
        "baseline_std": round(base_std, 4),
        "current_mean": round(curr_mean, 4),
        "z_shift": round(z_shift, 4) if math.isfinite(z_shift) else "inf",
        "drift_detected": z_shift > z_threshold,
        "z_threshold": z_threshold,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discovery", type=Path, default=DEFAULT_DISCOVERY_DATASET)
    parser.add_argument("--routing", type=Path, default=DEFAULT_ROUTING_CSV)
    args = parser.parse_args()

    discovery_report = validate_doctor_discovery_dataset(args.discovery)
    routing_report = validate_request_routing_csv(args.routing)
    all_valid = discovery_report["valid"] and routing_report["valid"]

    report = {
        "check": "clinical_ml_dataset_validation",
        "status": "passed" if all_valid else "failed",
        "discovery": discovery_report,
        "routing": routing_report,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    if not all_valid:
        sys.exit(1)


if __name__ == "__main__":
    main()
