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

The shared LLM client is disabled by default with `AI_FEATURES_ENABLED=false`.
Enable it only for an approved synthetic or de-identified workflow, configure
`LLM_TIMEOUT_SECONDS` and `LLM_MAX_INPUT_CHARS`, and keep provider credentials
outside source control. The client sends no request when the feature flag or API
key is absent and rejects prompts above the configured character budget.

The `/api/v1/ai/synthetic-summary` route is the first LLM integration. It is
doctor-role protected, requires an explicit synthetic-data confirmation, returns
an unpersisted draft, and always marks the result for doctor review. It is an
evaluation surface, not a patient-care feature; do not enable it for production
health information without a separate approved use case and data review.

Deep-learning routes additionally require `DL_INFERENCE_ENABLED=true`; this
flag is independent from `AI_FEATURES_ENABLED` so enabling an approved LLM
experiment cannot expose the untrained PyTorch models. The current deep-learning
implementation has no approved production weights and must remain disabled.

The Render staging blueprint enables the non-clinical Care Navigator and its
synthetic intent model, sets `AI_FEATURES_ENABLED=true`, and keeps
`DL_INFERENCE_ENABLED=false`. It also configures a per-user LLM request budget of
10 requests per hour. The production environment template keeps AI and deep
learning flags disabled. Changing these values requires an approved experiment,
synthetic or approved de-identified data, provider-cost review, and a rollback
plan.

The staging and production environment templates keep AI features disabled by
default and include the timeout, input-size, and request-budget settings.
Operators must change these values through the deployment
secret/configuration manager, not by editing runtime containers or committing
populated environment files.

The Care Navigator intent model classifies only the current app-help question
into a reviewed guide topic or an out-of-scope class. It uses a character
n-gram TF-IDF vectorizer and Linear SVM trained on hand-written synthetic
questions. It does not classify symptoms, read account records, or make care
decisions. A low decision margin falls back to the existing lexical matcher;
out-of-scope questions receive no guide. Its margin is not a calibrated
probability. See the [model card](care-navigator-intent-model-card.md). The
`CARE_NAVIGATOR_INTENT_MODEL_ENABLED` setting defaults to false and is enabled
only in the Render staging Blueprint.

The separate support-request category suggester first matches a small set of
clear, non-clinical coordination phrases, then uses TF-IDF/logistic regression
for other wording. Ambiguous or low-scoring requests still require the patient
to choose a category. These explicit matches improve common phrases such as
“I need help booking an appointment”; they do not assess symptoms or urgency.
The classifier score is not a calibrated probability. See
`docs/ai/request-category-evaluation.md` for the classifier-only synthetic
evaluation and its limits.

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
