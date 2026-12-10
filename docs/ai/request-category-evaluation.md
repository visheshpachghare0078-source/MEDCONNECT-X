# Support-request classifier: synthetic evaluation

**Evaluation date:** 2026-12-05  
**Purpose:** Competition-demo evidence for the non-clinical support-request category suggestion.  
**Data:** Hand-written synthetic examples only; no patient records were used.

## Results

The model's top-ranked category matched the expected label for **15 of 16** held-out examples (**93.75% top-1 accuracy**). Macro F1 was **0.9365**.

These figures evaluate the TF-IDF/logistic-regression classifier by itself.
The app also recognizes a small set of explicit non-clinical support phrases
before using the classifier. A unique explicit match can produce a suggestion
even when the classifier score is below `0.42`; if multiple category phrase
patterns match, the app falls back to the classifier and can still abstain.

For the classifier-only evaluation, suggestions were displayed when the model
score was at least `0.42`:

- It displayed suggestions for **7 of 16** examples (**43.75% coverage**).
- **7 of 7** displayed suggestions matched the expected label in this small set.
- It abstained on the other **9** examples, leaving category selection to the patient.
- One top-ranked category was wrong: “I need to open the PDF from my visit” ranked as appointment help. Its score was below `0.42`, so the app did not show that category as a suggestion.

The score is a model output, not a calibrated probability that the suggestion is correct.

## Method

- The classifier was fitted on the 80 examples in `backend/app/ml/request_category_data.py` under `REQUEST_CATEGORY_EXAMPLES` (20 examples per category).
- Evaluation used the separate 16-example `SYNTHETIC_EVALUATION_EXAMPLES` set in that file (4 examples per category). The classifier imports only the training examples. There were no exact text duplicates after case-folding and whitespace normalization.
- The evaluated pipeline uses TF-IDF word unigrams and bigrams with logistic regression, matching `backend/app/ml/request_category_classifier.py`.
- Top-1 accuracy and macro precision, recall, and F1 were calculated over all 16 top-ranked predictions. Suggestion coverage and accepted-suggestion accuracy were calculated using the app's `0.42` cutoff.

Confusion matrix (rows are expected labels; columns are top-ranked labels):

| Expected \\ Predicted | Account/connection | Appointment | Prescription records | Records/documents |
|---|---:|---:|---:|---:|
| Account/connection | 4 | 0 | 0 | 0 |
| Appointment | 0 | 4 | 0 | 0 |
| Prescription records | 0 | 0 | 4 | 0 |
| Records/documents | 0 | 1 | 0 | 3 |

## Limits and safe use

This is a small, synthetic development check—not evidence of performance on real patient requests. The examples are hand-written, the set is small, and the model's scores are not calibrated. Real request language, spelling variation, ambiguous requests, and category distribution may differ. No improvement in clinic workload or response time has been measured.

Use the feature only to suggest a category for non-clinical coordination requests. The patient chooses the category; the model must not assess medical urgency, triage symptoms, or submit a request on its own. Do not enter real patient data into this demo evaluation.

## Competition-demo wording

> On a small 16-example synthetic holdout, the model's top category matched the expected label 15 times. At the current confidence cutoff, it showed a suggestion for 7 examples, and all 7 matched; it abstained on the remaining 9 so the patient could choose. These are early synthetic results, not measured real-world performance.
