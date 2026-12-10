# Model card: verified doctor profile relevance ranker

## Identity and intended use

- Version: `doctor-relevance-tfidf-logreg-synthetic-v1`
- Status: experimental competition prototype; not clinically validated.
- Task: reorder already verified doctor results for an explicit specialty phrase.
- Input: current search text, verified specialty label, and optional public bio.
- Output: ranked results. The model score is internal and is not a probability
  or a measure of clinical suitability.
- Patients remain responsible for choosing a doctor. The model must not infer
  specialty from symptoms, use patient records, or restrict directory access.

## Model and data

- Algorithm: word TF-IDF features with logistic regression. Query/profile token
  interactions are added as features to learn phrase-to-profile relevance.
- Training: fitted in-process from hand-authored synthetic query/profile pairs;
  no patient data or persisted model artifact is used.
- Runtime profile fields: verified specialty and optional public bio only.
- Example: “heart doctor” is first mapped to the explicit verified specialty
  `cardiology`; matching verified cardiology profiles are then ranked.

## Limits and review

The synthetic examples are small and cannot establish real-world ranking
quality, fairness, or clinical suitability. Do not use the ranking to diagnose,
triage, recommend treatment, or make a care decision. Review with a
representative, approved relevance set before making performance claims or
using it beyond a demo. The feature shares the existing
`DOCTOR_DISCOVERY_RANKING_ENABLED` rollout switch; disabling it restores the
prior directory ordering behavior.
