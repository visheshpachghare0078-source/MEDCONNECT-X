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