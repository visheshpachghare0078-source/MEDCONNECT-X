# Machine Learning

This directory isolates datasets, experiments, model training, evaluation, preprocessing, and inference from the main backend. The backend can call a stable inference boundary later without coupling its core modules to notebooks or training code.

Do not commit private healthcare data, model artifacts, credentials, or generated outputs. Use approved, de-identified datasets and document provenance in the relevant experiment notes.

## Structure

- `datasets/`: dataset documentation and local dataset references
- `notebooks/`: exploratory and reproducible analysis notebooks
- `models/`: model definitions and version metadata
- `training/`: training workflows
- `inference/`: inference interfaces and runtime code
- `preprocessing/`: reusable data preparation steps
- `evaluation/`: metrics and evaluation reports

The initial preprocessing utility is `preprocessing/split_by_group.py`. It keeps
records from one subject in a single split and omits the grouping key from output
files by default. The first runtime ML feature is an experimental lexical ranker
for explicit doctor-name searches; it is documented in
`models/doctor-discovery-name-ranker.md`. No clinical prediction model is
approved for product use. See `docs/ai-ml/model-governance.md` before starting an
experiment.
