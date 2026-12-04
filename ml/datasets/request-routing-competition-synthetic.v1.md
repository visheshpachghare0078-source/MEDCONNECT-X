# Request routing competition set: synthetic v1

## Identity and provenance

- Dataset ID: `medconnect-request-routing-competition-synthetic-v1`
- Type: AI-assisted synthetic phrases; no patient or production messages
- Size: 32 short phrases arranged as 16 paired scenario groups
- Status: draft for two-person human review; labels are intentionally blank
- File: `ml/datasets/request-routing-competition-review.csv`
- Permitted use: competition demonstration and offline evaluation after review

## Intended use

Reviewers assign one supported, non-clinical coordination category to each
phrase. The examples must not be used to claim real-world model accuracy,
clinical safety, or readiness for patient-care routing.

## Review and evaluation

Two team members should label separate copies without seeing the model output or
each other's labels. Merge their labels into the review CSV. If they disagree, a
third reviewer records an adjudicated label, an opaque reviewer alias, and a
short reason code. Keep paired scenario groups together in the holdout split.

Once labels are complete, use
[`../training/README.md`](../training/README.md) to produce a group-separated
holdout report. Keep this synthetic result separate from the existing
hand-authored baseline report.

## Limitations

The set is small, English-only, and artificial. Label agreement shows how well
reviewers apply the category guide to these phrases; model metrics measure only
this synthetic competition set. Neither result estimates performance on real
patients or clinic workflows.
