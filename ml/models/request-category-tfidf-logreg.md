# Request category classifier - demo model card

## Intended use

Suggest one in-app section for a single, non-clinical support request:
appointment help, records/documents, account/doctor connection, or access to an
existing prescription record. The patient reviews the suggestion and chooses
whether to open that section.

The patient must confirm the category. Confirming creates a category-only support
request in the administrator queue. It does not change an appointment or make a
clinical decision.

## Model

- Version: `request-category-tfidf-logreg-synthetic-v1`
- Method: word unigram/bigram TF-IDF features plus scikit-learn Logistic Regression
- Training data: 80 hand-authored synthetic phrases; see `ml/datasets/request-routing-synthetic.v1.md`
- Runtime: model is fitted from the packaged synthetic examples on first request and cached in each API process
- Abstention: when the top score is below 0.42, the API asks the user to choose manually
- Score meaning: raw model output score; not calibrated probability of correctness

## Evaluation

Run `python ml/evaluation/evaluate_request_category.py` from the repository root.
The script evaluates a separately authored set of 16 synthetic phrases and
reports accuracy, macro F1, per-category results, confusion matrix, suggestion
coverage, and accuracy among suggestions. The generated report is
`ml/evaluation/request-routing-synthetic-v1.report.json`.

These results show behavior on author-written demo examples only. They are not
real-world validation and do not justify automated routing or patient-care use.

## Safety and privacy boundaries

- Use only for coordination/admin requests, not symptoms, triage, treatment, or diagnosis.
- Keep human confirmation before opening a suggested app section.
- The request text is sent to the MEDCONNECT X API for this prediction but is not persisted by this feature.
- A short-lived signed token carries the model's category (or abstention) and version back with the confirmed request. The database stores that model output beside the patient-confirmed category, but never stores the typed text.
- A changed category is a useful correction signal, not verified ground truth. Do not automatically add these records to training data; staff review and an approved labeling process are required.
- Do not submit real patient messages until privacy, security, and data-use reviews approve the workflow.
- The model does not send text to an external language-model provider.

## Next evidence needed

Before a real pilot, collect appropriately approved and de-identified examples,
have staff label them with a written category guide, use patient-group-aware and
time-aware evaluation where appropriate, review errors by language and relevant
groups, assess calibration and abstention, and run a human-reviewed pilot. Do
not auto-route until the workflow owner approves performance and fallback rules.

The collection, privacy, and double-review process for any real examples is
documented in [`../datasets/request-routing-labeling-protocol.md`](../datasets/request-routing-labeling-protocol.md).
