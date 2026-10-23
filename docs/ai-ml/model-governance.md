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

The doctor discovery workflow now includes conservative, rule-based natural
language specialty matching alongside an experimental lexical ranker for
explicit doctor-name searches. The matcher recognizes a documented set of
explicit specialty aliases (for example, “heart doctor” maps to cardiology) and
filters only against verified provider specialty labels. It does not infer a
specialty from symptoms, consume patient health records, or choose a provider;
patients still choose from the verified directory. A small fictional,
hand-labeled retrieval benchmark now checks
implementation behavior; it is not representative real-world validation and
must not be described as clinical, personalized, or fairness evidence. See the
model card and dataset cards under `ml/`. The grouped dataset split utility
remains the starting point for future supervised experiments.

The ranker is controlled by `DOCTOR_DISCOVERY_RANKING_ENABLED`. It is disabled
by default in application settings and in the production template; the local
and staging templates opt in. To roll back the ranker, set the flag to `false`
and restart the API. Name searches then use case-insensitive substring matching
and alphabetical ordering. The backend workflow tests exercise both the
enabled fuzzy-name path and the disabled fallback. This switch is a code-level
fallback, not a tested production rollback or monitoring control.
