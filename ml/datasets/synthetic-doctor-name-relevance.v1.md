# Dataset card: synthetic doctor-name relevance benchmark

## Identity and provenance

- Dataset name and version: MEDCONNECT X synthetic doctor-name relevance v1
- Source: Fictional names and hand-authored queries in
  `ml/evaluation/doctor_discovery_queries.v1.json`
- Population: Ten fictional provider names; no real provider or patient records
- License and permitted uses: Internal development evaluation only
- Labels: The expected provider IDs for explicit name searches, plus one
  no-match query to measure ranker abstention
- Collection date/geography: Not applicable; this is static synthetic data

## Intended use and limitations

- Intended task: Check deterministic lexical retrieval behavior on exact names,
  case and punctuation changes, small spelling differences, diacritics,
  similar-name collisions, short names, title omission, and a no-match query.
- Excluded uses: Clinical decisions, provider credentialing, patient
  personalization, demographic fairness claims, or production ranking approval
- Evaluation split: Not applicable; this is a compact retrieval benchmark, not
  a training corpus
- Known limitations: Small size, hand-authored labels, English-oriented names,
  limited scripts, and no representation of real search behavior
- Privacy: No patient information, real provider data, raw search histories, or
  contact details are included

Metrics from this set are implementation checks only. A separate approved,
representative relevance set and human review are required before claiming
real-world retrieval quality.
