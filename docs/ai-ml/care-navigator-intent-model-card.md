# Care Navigator intent model card

**Model version:** `care-navigator-intent-char-tfidf-linearsvc-synthetic-v1`  
**Status:** Staging experiment; disabled by default outside the Render staging Blueprint.  
**Evaluation date:** 2026-12-05

## Intended task

Classify a patient's current, non-clinical app-help question into one reviewed
Care Navigator guide topic: `find_care`, `requests`, `account_help`,
`appointments`, `doctor_chat`, `records`, or `privacy`. A separate
`out_of_scope` label helps the navigator avoid sending unrelated questions to a
help article.

The model selects a guide topic; the existing LLM writes a short answer from
that approved guide. The model does not make a medical or administrative
decision, submit a request, change an account, or decide which provider the user
should choose.

## Intended users and boundaries

- **User:** an authenticated patient using the Care Navigator.
- **Inputs:** the current chat question only. The classifier runs in the API
  process and does not call an external model provider or save the text.
- **Output:** a guide intent and an SVM decision margin. The margin is not a
  probability or calibrated confidence.
- **Clinical boundary:** the existing clinical-word guard runs before intent
  routing. The feature must not assess symptoms, diagnose, triage urgency,
  recommend treatment, or interpret records. The word guard is incomplete; this
  remains app-help software, not a medical safety detector.
- **Human-facing behavior:** a high-margin app-help intent selects one reviewed
  guide. A low-margin prediction, including an uncertain `out_of_scope` result,
  falls back to the existing keyword matcher. A high-margin `out_of_scope`
  prediction selects no guide, so the API returns its fixed scope response.
- **External processing:** if a guide is selected, the current question and up
  to six recent turns are still sent to the configured LLM provider with the
  guide text. The existing notice asks users not to enter symptoms, record
  details, or personal identifiers. The new classifier adds no provider call.

## Model and training

- **Algorithm:** character-boundary TF-IDF n-grams (length 2–5) with a
  class-balanced linear Support Vector Machine (`LinearSVC`).
- **Training data:** 64 hand-written synthetic English app-help questions, 8
  for each of the 7 guide topics plus 8 unrelated, non-clinical examples.
- **Data provenance:** authored for this prototype on 2026-12-05. No patient or
  account data, external dataset, model artifact, or third-party pretrained
  weights are used.
- **Source:** `backend/app/ml/care_navigator_intent_data.py`; the classifier
  imports only `TRAINING_EXAMPLES`.
- **Runtime:** the model is fitted from these examples in-process and cached for
  the life of the API worker. No serialized model file is loaded.

## Evaluation

Three separate synthetic sets are kept outside the classifier: a 26-example
calibration set, a 26-example development set for comparing model families, and
a 26-example final holdout. The final holdout contains 3 examples for each
in-scope guide topic and 5 out-of-scope examples. There were no exact text
duplicates across these sets or the training set after case-folding and
whitespace normalization. All examples are hand-written and small; this is not
an independent real-world study.

On the final holdout:

- Top-1 intent accuracy was **23/26 (88.5%)**; macro F1 was **0.8837**.
- The margin cutoff was selected using the separate calibration set and set to
  `0.15`.
- The classifier selected a guide for **11/21 in-scope** questions; all **11**
  selected guides matched the expected label in this holdout.
- The integrated router returned the expected guide among its results for
  **19/21** in-scope questions. When the model abstained, it used the existing
  keyword matcher.
- The integrated router returned no guide for **5/5** out-of-scope questions.
  On this same small set, keyword-only retrieval returned help guides for 3/5
  out-of-scope questions.

These are development measurements on synthetic prompts, not expected real
user performance. Do not present them as clinical accuracy or proof of improved
clinic outcomes. The holdout includes only English phrasing and does not test
Hindi or Marathi.

For a separate volunteer wording pilot, use the [review sheet](care-navigator-review-sheet.md)
and the offline evaluator at `backend/app/ml/care_navigator_evaluation.py`.
That evaluator rejects overlap with the existing synthetic sets, prints
aggregate metrics only, and does not write prompts or retrain the model. A
volunteer pilot is still not representative real-world validation.

## Known errors and limitations

- Two appointment prompts fell back to keyword retrieval and surfaced the
  `requests` guide instead of the appointment guide.
- Low-margin fallback preserves the old behavior, including its possible
  keyword misroutes.
- Synthetic writing may be simpler and more consistent than real questions.
- The small dataset cannot establish language coverage, fairness, robustness,
  or operational impact. The margin is not calibrated.
- The model should not be trained on request history or health data without a
  separate approved data and privacy review.

## Deployment and rollback

`CARE_NAVIGATOR_INTENT_MODEL_ENABLED` defaults to `false`. The Render staging
Blueprint opts in. Set it to `false` and restart the API to restore the prior
keyword-only guide retrieval. Production environment templates leave it off.
The unrelated untrained PyTorch risk endpoints remain disabled via
`DL_INFERENCE_ENABLED=false`.
