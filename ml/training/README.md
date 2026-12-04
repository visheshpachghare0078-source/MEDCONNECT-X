# Training

Training workflows remain isolated from backend runtime code and must document dataset provenance.

## Request-category evaluation

Follow [`../datasets/request-routing-labeling-protocol.md`](../datasets/request-routing-labeling-protocol.md)
before preparing examples. Keep real-data CSVs only in approved secure storage
outside this repository. The blank label template is a schema reference; the
competition review sheet contains synthetic examples only.

For the competition demo, use only synthetic phrases and set `source_type` to
`synthetic`. Two team reviewers should label them independently. The output
will be named a synthetic competition demo and must not be presented as
real-world validation. Start with
[`../datasets/request-routing-competition-review.csv`](../datasets/request-routing-competition-review.csv)
and have reviewers annotate separate copies independently before merging their
labels with non-identifying aliases. Keep any real approved data in a separate
file and use `approved_deidentified` for that run.

Run the grouped holdout evaluator from the repository root:

```sh
python ml/training/evaluate_approved_request_data.py \
  --input ml/datasets/request-routing-competition-review.csv \
  --report-output /secure/path/request-routing-report.json \
  --candidate-model-output /secure/path/request-category-candidate.joblib
```

The evaluator requires an allowed source type, permitted training/evaluation use,
two distinct reviewers, an adjudicated category, and a pseudonymous group key.
Disagreements require an adjudicator ID and reason code; the report includes
reviewer agreement and Cohen's kappa.
It keeps examples from the same group on one side of the holdout and does not
write message text into the report. It cannot independently confirm consent,
approval, or de-identification. The optional model artifact is a candidate only;
keep it in approved secure storage and do not connect it to the app without
separate review and workflow approval. The script does not change the deployed
model.
