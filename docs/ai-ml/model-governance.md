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

The first runtime ML feature is an experimental lexical ranker for explicit
doctor-name searches. It uses only verified provider display names, does not
consume patient health records or interpret symptoms, and leaves provider choice
to the user. See the model card and provider-directory dataset card under
`ml/`. It has no labeled evaluation set and must not be described as validated
or personalized. The grouped dataset split utility remains the starting point
for future supervised experiments.
