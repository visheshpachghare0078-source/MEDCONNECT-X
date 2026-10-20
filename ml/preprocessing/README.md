# Preprocessing

`split_by_group.py` creates deterministic train, validation, and test CSVs while
keeping all rows for each subject or entity in one split. For a patient-level
dataset, use a de-identified patient key as the group column. The key is removed
from output files unless `--keep-group-column` is explicitly passed. A summary
manifest records row and group counts plus optional label counts without
listing group IDs. Fractions are applied to the number of groups, so row counts
may differ from the requested proportions when groups contain different numbers
of records. Treat manifests as sensitive when label counts or cohort sizes could
reveal information about a small population.

Example:

```sh
python ml/preprocessing/split_by_group.py \
  --input /secure/path/deidentified.csv \
  --output-dir ml/outputs/experiment-001 \
  --group-column patient_key \
  --label-column target
```

Keep source data and generated splits outside version control. This utility only
controls grouping; it does not de-identify data, stratify labels, or establish
that a dataset is approved for a particular use.
