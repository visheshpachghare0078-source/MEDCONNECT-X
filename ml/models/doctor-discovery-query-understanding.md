# Model card: specialty query understanding

## Identity

- Version: 1.0.0 rule-based baseline
- Intended task: Map a short, explicit natural-language specialty phrase to a
  specialty label for verified-doctor directory filtering.
- Implementation: `backend/app/ml/doctor_query_understanding.py`
- Training: None. This is a deterministic alias dictionary, not a trained ML
  model.

## Intended and excluded uses

- Example: “heart doctor” maps to the verified specialty label `cardiology`.
- Users always select a doctor from the verified directory themselves.
- It does not interpret symptoms, infer a diagnosis or urgency, recommend a
  treatment, or choose a doctor for the patient.
- Mixed or unrecognized text abstains and falls back to existing name search.

## Inputs, outputs, and limitations

- Input: Patient-entered directory query text, processed in memory.
- Output: One of the fixed specialty labels or no interpretation.
- The recognized phrase list is English-only, incomplete, and can miss local
  names for specialties. It may match too broadly where specialty labels are
  themselves broad. It does not use a language model or external service.
- No patient health history, profile data, or stored query history is used.
- Raw query text and interpretation results must not be added to logs.

## Evaluation and operations

- There is no performance claim or learned model artifact. Review alias changes
  with product and clinical stakeholders before widening the vocabulary.
- The feature shares the existing doctor-directory API and rate limit. Disable
  or roll back by reverting the code change; unmatched phrases continue using
  the existing name-search behavior.
