# Evaluation

Record metrics, calibration assumptions, subgroup error analysis, and
limitations for each experimental model here. Document how train, validation,
and test data were separated; use group-level separation when one subject can
contribute multiple records. Metrics from synthetic data are development checks,
not evidence of real-world performance.

## Doctor-name retrieval baseline

Run the synthetic benchmark from the repository root with:

```sh
backend/.venv/bin/python ml/evaluation/evaluate_doctor_discovery.py
```

The evaluator imports the actual backend ranker, reports hit rate at 1 and 3,
MRR at 3, and abstention on no-match queries, and emits per-query-slice metrics.
Its report records Python/scikit-learn versions and hashes of the dataset and
ranker source and the active minimum-similarity threshold so a result can be
reproduced. The ranker has a conservative 0.15 development cutoff to abstain
when lexical overlap is weak. Do not treat this fictional, hand-labeled
benchmark as evidence of real-world relevance or fairness; threshold selection
must be revisited against an approved, human-reviewed relevance set before a
broader pilot.

The checked-in v1 report covers 11 synthetic queries: it records hit rate at 1
of 1.0 for the 10 positive cases and abstention of 1.0 for the single no-match
case. These small, hand-authored examples are a regression aid only.
