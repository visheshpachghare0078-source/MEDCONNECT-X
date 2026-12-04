# Request routing: data approval and labeling protocol

## Purpose and boundary

Prepare a human-reviewed dataset for the narrow task of suggesting one of the
four non-clinical support categories used by the app. The model must not be used
to diagnose, assess urgency, recommend treatment, or prescribe.

The current request queue stores the patient's selected category, the model's
suggestion, and account-linked request metadata. Those records are operational
feedback, not approved training examples or verified labels. Do not export them
into a model dataset by default.

## Approval gate before collecting real examples

1. Write down the intended task, users, data fields, storage location, retention
   period, and who can access the examples.
2. Get written approval from the data owner and the organization's privacy or
   research-review process, as applicable. Confirm the allowed model-training
   and evaluation uses before collecting or exporting any text.
3. If the approved basis requires participant notice or consent, complete that
   step before collection. Do not infer consent from use of the app.
4. Keep approval records in the organization's controlled system. Put only a
   non-sensitive approval reference in the dataset card.
5. If approval is absent or unclear, use synthetic examples only.
6. In the CSV, set `approved_for_ml` to `true` and `permitted_use` to
   `train_and_evaluation` only after that exact use has been approved.

## Privacy-safe handling

- Collect only one short, non-clinical support request per example.
- Exclude symptoms, diagnoses, treatment details, prescriptions, medical record
  contents, and emergencies. Route these examples to the appropriate approved
  human workflow; do not force them into one of the four model labels.
- Remove names, email addresses, phone numbers, account identifiers, exact
  dates, facility or clinician names, and unnecessary location details before
  annotators see the text.
- Keep source text and any re-identification key only in approved, access-
  controlled storage. Never put either in Git, issue trackers, chat, or this
  repository. A pseudonymous split key must not reveal the account or patient.
- Set and follow an approved retention and deletion schedule. De-identification
  reduces risk but does not guarantee that text cannot be recognized.

## Annotation procedure

1. Give each example an opaque ID. Do not show annotators the model suggestion.
2. Two trained reviewers independently assign one label using the definitions
   below. They should not see each other's labels before submitting.
3. If the labels differ, a designated reviewer adjudicates using the same guide.
   Store only the final label and a short reason code, never free-form notes that
   could reintroduce identifying details.
4. Exclude examples that are ambiguous, contain multiple requests, are clinical,
   or fall outside the four supported categories. Do not use an `other` label as
   a shortcut for unresolved cases.
5. Record who reviewed each example using approved reviewer IDs and version the
   label guide with the dataset.

### Category guide

- `appointment_change`: book, reschedule, cancel, or ask about a visit.
- `records_documents`: find, upload, download, or correct a health document.
- `account_connection`: sign-in, profile, account access, or doctor-connection
  support.
- `prescription_records`: find or access an existing prescription record only;
  never advice about medication or changes to a prescription.
- Exclude emergencies, clinical questions, multiple requests, and unclear text
  from this dataset. They are not additional model classes.

## Dataset split and evaluation

- Keep the final test set separate from training and threshold tuning.
- Split by the pseudonymous person/group key so examples from one person cannot
  appear in both training and test data. Prefer a later-time test set when there
  are enough approved examples.
- Report category counts, percent reviewer agreement, and Cohen's kappa before
  model metrics. Adjudicate disagreements and record an opaque adjudicator ID.
- Report precision, recall, F1, confusion matrix, suggestion coverage, and
  abstention rate for each category. Review errors and slices only where the
  approved sample size supports a meaningful, privacy-safe comparison.
- Do not describe patient acceptance as model correctness. Do not train directly
  from patient corrections; use the independent human-reviewed final label.
- Keep the current synthetic evaluation as a separate baseline. Do not combine
  synthetic and real examples without recording their source and purpose.

## Repository handoff

Use `request-routing-label-template.csv` as a schema reference only. Keep any
filled copy outside this repository until the data owner has approved the
dataset, storage, and permitted use. Complete a dataset card before an approved
dataset enters a controlled training workflow. The trained model must remain a
candidate until evaluation and workflow owners approve its specific use. Model
artifacts contain learned vocabulary and weights, so store them in the same
approved secure environment as the dataset.
