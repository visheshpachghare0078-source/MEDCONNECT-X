# AI/ML development guardrails

The ML directory is an experimentation area, not a production clinical decision
system. No model may diagnose, triage urgency, recommend treatment, or select a
prescription in the current product.

Before adding a model, document:

- Its narrowly defined task, intended users, and decisions it must not make.
- Dataset provenance, license, collection period, geography, consent or approval
  basis, de-identification method, and known gaps.
- Input fields, output meaning, confidence interpretation, and a safe abstain path.
- A model card with version, training procedure, limitations, and rollback owner.
- Evaluation design, including subject-level separation when records from the
  same person could otherwise appear in both training and evaluation data.
- Error analysis across relevant groups and a human review path for uncertain
  outputs.

Do not commit patient datasets, model artifacts, credentials, or inference logs.
Use synthetic examples for interface work; do not present synthetic-data metrics
as evidence of real-world performance. Keep raw text and identifiers out of model
logs. Any future model that processes health information needs an explicitly
approved use case and dataset before product integration.

The first implementation in this phase is a grouped dataset split utility. It
provides reproducible data preparation without making a clinical prediction.
