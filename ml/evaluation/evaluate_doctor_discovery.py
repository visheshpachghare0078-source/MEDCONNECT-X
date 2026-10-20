"""Reproducibly evaluate the doctor-name ranker on a synthetic labeled set."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import sklearn

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET = Path(__file__).with_name("doctor_discovery_queries.v1.json")
RANKER_SOURCE = REPO_ROOT / "backend/app/ml/doctor_discovery_ranker.py"
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.ml.doctor_discovery_ranker import DoctorDiscoveryRanker  # noqa: E402
from app.schemas.verification import DoctorDirectoryItem  # noqa: E402


def _metrics(rows: list[dict[str, Any]], *, cutoff: int) -> dict[str, float | int]:
    positive_rows = [row for row in rows if row["relevant_ids"]]
    if positive_rows:
        hits_at_1 = sum(
            bool(set(row["ranked_ids"][:1]) & set(row["relevant_ids"]))
            for row in positive_rows
        )
        hits_at_k = sum(
            bool(set(row["ranked_ids"][:cutoff]) & set(row["relevant_ids"]))
            for row in positive_rows
        )
        reciprocal_ranks = []
        for row in positive_rows:
            reciprocal_rank = 0.0
            for rank, doctor_id in enumerate(row["ranked_ids"][:cutoff], start=1):
                if doctor_id in row["relevant_ids"]:
                    reciprocal_rank = 1.0 / rank
                    break
            reciprocal_ranks.append(reciprocal_rank)
        positive_count = len(positive_rows)
        hit_at_1 = hits_at_1 / positive_count
        hit_at_k = hits_at_k / positive_count
        mrr_at_k = sum(reciprocal_ranks) / positive_count
    else:
        hit_at_1 = hit_at_k = mrr_at_k = 0.0

    no_match_rows = [row for row in rows if not row["relevant_ids"]]
    abstention_rate = (
        sum(not row["ranked_ids"] for row in no_match_rows) / len(no_match_rows)
        if no_match_rows
        else 0.0
    )
    return {
        "query_count": len(rows),
        "positive_query_count": len(positive_rows),
        "hit_rate_at_1": round(hit_at_1, 4),
        f"hit_rate_at_{cutoff}": round(hit_at_k, 4),
        f"mrr_at_{cutoff}": round(mrr_at_k, 4),
        "no_match_query_count": len(no_match_rows),
        "no_match_abstention_rate": round(abstention_rate, 4),
    }


def evaluate(dataset_path: Path, *, cutoff: int) -> dict[str, Any]:
    raw = dataset_path.read_bytes()
    dataset = json.loads(raw)
    providers = [DoctorDirectoryItem.model_validate(item) for item in dataset["providers"]]
    provider_ids = {provider.doctor_id for provider in providers}
    rows: list[dict[str, Any]] = []

    for query in dataset["queries"]:
        relevant_ids = query["relevant_ids"]
        if not set(relevant_ids).issubset(provider_ids):
            raise ValueError(f"Query {query['query_id']} labels an unknown provider.")
        ranked = DoctorDiscoveryRanker.rank(
            providers,
            name_query=query["query"],
            limit=len(providers),
        )
        rows.append(
            {
                "query_id": query["query_id"],
                "slice": query["slice"],
                "relevant_ids": relevant_ids,
                "ranked_ids": [doctor.doctor_id for doctor in ranked],
            }
        )

    slices: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        slices[row["slice"]].append(row)

    return {
        "benchmark_id": dataset["benchmark_id"],
        "data_type": dataset["data_type"],
        "model_version": "0.1.0",
        "cutoff": cutoff,
        "minimum_similarity_threshold": DoctorDiscoveryRanker.MIN_SIMILARITY,
        "dataset_sha256": hashlib.sha256(raw).hexdigest(),
        "ranker_source_sha256": hashlib.sha256(RANKER_SOURCE.read_bytes()).hexdigest(),
        "python_version": platform.python_version(),
        "scikit_learn_version": sklearn.__version__,
        "provider_count": len(providers),
        "metrics": _metrics(rows, cutoff=cutoff),
        "slice_metrics": {
            name: _metrics(slice_rows, cutoff=cutoff)
            for name, slice_rows in sorted(slices.items())
        },
        "limitations": [
            "Synthetic names and hand-authored labels are development checks only.",
            "Results do not establish real-world relevance, fairness, or clinical benefit.",
            "The benchmark measures name retrieval only; specialty does not affect ranking.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--cutoff", type=int, default=3)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.cutoff < 1:
        parser.error("--cutoff must be at least 1")

    report = json.dumps(evaluate(args.dataset, cutoff=args.cutoff), indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
    else:
        print(report, end="")


if __name__ == "__main__":
    main()
