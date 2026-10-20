"""Create reproducible train, validation, and test CSVs by entity group.

For patient-level datasets, pass a de-identified patient key as ``--group-column``
so rows for the same person stay in one split. The key is omitted from output
files by default to prevent it from becoming a model feature.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


SPLIT_NAMES = ("train", "validation", "test")


def split_rows(
    rows: list[dict[str, str]],
    *,
    group_column: str,
    train_fraction: float,
    validation_fraction: float,
    test_fraction: float,
    seed: int,
) -> dict[str, list[dict[str, str]]]:
    """Split rows by group using a deterministic shuffle of unique group keys."""
    fractions = (train_fraction, validation_fraction, test_fraction)
    if any(
        not math.isfinite(fraction) or fraction <= 0 or fraction >= 1
        for fraction in fractions
    ):
        raise ValueError("Each split fraction must be greater than 0 and less than 1.")
    if abs(sum(fractions) - 1.0) > 1e-8:
        raise ValueError("Train, validation, and test fractions must sum to 1.")
    if not rows:
        raise ValueError("The input CSV contains no data rows.")
    if group_column not in rows[0]:
        raise ValueError(f"Group column {group_column!r} is missing from the input CSV.")

    rows_by_group: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row_number, row in enumerate(rows, start=2):
        group_value = row.get(group_column, "").strip()
        if not group_value:
            raise ValueError(f"Group column is empty on CSV row {row_number}.")
        rows_by_group[group_value].append(row)

    group_keys = sorted(rows_by_group)
    if len(group_keys) < len(SPLIT_NAMES):
        raise ValueError("At least three unique groups are required to create three splits.")

    random.Random(seed).shuffle(group_keys)
    test_count = max(1, round(len(group_keys) * test_fraction))
    validation_count = max(1, round(len(group_keys) * validation_fraction))
    train_count = len(group_keys) - test_count - validation_count
    if train_count < 1:
        raise ValueError(
            "Not enough unique groups for the requested fractions; add more groups "
            "or adjust the fractions."
        )

    test_groups = set(group_keys[:test_count])
    validation_groups = set(group_keys[test_count : test_count + validation_count])
    train_groups = set(group_keys[test_count + validation_count :])
    group_assignments = {
        **{group: "train" for group in train_groups},
        **{group: "validation" for group in validation_groups},
        **{group: "test" for group in test_groups},
    }

    result = {name: [] for name in SPLIT_NAMES}
    for group, group_rows in rows_by_group.items():
        result[group_assignments[group]].extend(group_rows)
    return result


def create_splits(
    input_path: Path,
    output_dir: Path,
    *,
    group_column: str,
    label_column: str | None,
    train_fraction: float,
    validation_fraction: float,
    test_fraction: float,
    seed: int,
    keep_group_column: bool,
) -> dict[str, dict[str, Any]]:
    """Read a CSV, write grouped splits, and return a summary manifest."""
    output_paths = [output_dir / f"{name}.csv" for name in SPLIT_NAMES]
    output_paths.append(output_dir / "split_manifest.json")
    if input_path.resolve() in {path.resolve() for path in output_paths}:
        raise ValueError("The output files would overwrite the input CSV.")

    with input_path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        fieldnames = reader.fieldnames
        if not fieldnames:
            raise ValueError("The input CSV must contain a header row.")
        if label_column and label_column not in fieldnames:
            raise ValueError(f"Label column {label_column!r} is missing from the input CSV.")
        rows = list(reader)

    splits = split_rows(
        rows,
        group_column=group_column,
        train_fraction=train_fraction,
        validation_fraction=validation_fraction,
        test_fraction=test_fraction,
        seed=seed,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    output_fields = list(fieldnames)
    if not keep_group_column:
        output_fields.remove(group_column)

    report: dict[str, dict[str, Any]] = {}
    for name, split in splits.items():
        output_path = output_dir / f"{name}.csv"
        with output_path.open("w", encoding="utf-8", newline="") as destination:
            writer = csv.DictWriter(destination, fieldnames=output_fields)
            writer.writeheader()
            writer.writerows(
                {key: row.get(key, "") for key in output_fields} for row in split
            )

        entry: dict[str, Any] = {
            "rows": len(split),
            "groups": len({row[group_column] for row in split}),
        }
        if label_column:
            entry["label_counts"] = dict(
                sorted(Counter(row.get(label_column, "") for row in split).items())
            )
        report[name] = entry

    manifest = {
        "group_column": group_column,
        "group_column_written": keep_group_column,
        "seed": seed,
        "requested_fractions": {
            "train": train_fraction,
            "validation": validation_fraction,
            "test": test_fraction,
        },
        "splits": report,
    }
    with (output_dir / "split_manifest.json").open(
        "w", encoding="utf-8", newline="\n"
    ) as destination:
        json.dump(manifest, destination, indent=2, sort_keys=True)
        destination.write("\n")
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Split a CSV into train/validation/test files by group."
    )
    parser.add_argument("--input", required=True, type=Path, help="Source CSV path.")
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Directory for split CSVs and the summary manifest.",
    )
    parser.add_argument(
        "--group-column",
        required=True,
        help="Column containing the de-identified subject or entity key.",
    )
    parser.add_argument("--label-column", help="Optional target label column for counts.")
    parser.add_argument("--train-fraction", type=float, default=0.70)
    parser.add_argument("--validation-fraction", type=float, default=0.15)
    parser.add_argument("--test-fraction", type=float, default=0.15)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--keep-group-column",
        action="store_true",
        help="Include the group key in split CSVs (omitted by default).",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        report = create_splits(
            args.input,
            args.output_dir,
            group_column=args.group_column,
            label_column=args.label_column,
            train_fraction=args.train_fraction,
            validation_fraction=args.validation_fraction,
            test_fraction=args.test_fraction,
            seed=args.seed,
            keep_group_column=args.keep_group_column,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    for name in SPLIT_NAMES:
        print(f"{name}: {report[name]['rows']} rows, {report[name]['groups']} groups")


if __name__ == "__main__":
    main()
