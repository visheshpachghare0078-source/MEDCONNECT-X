# Model card: verified doctor name ranker

## Identity

- Model version: 0.1.0 experimental retrieval baseline
- Owner and review date: MEDCONNECT X project; review before enabling beyond development
- Code and artifact location: `backend/app/ml/doctor_discovery_ranker.py`; no trained artifact is stored
- Intended task: Rank already verified doctor-directory entries for an explicit doctor-name search

## Intended and excluded uses

- Intended users and workflow: Signed-in users search the existing verified-doctor directory by name and select a result themselves
- Outputs and how to interpret them: Ordered directory entries based on character n-gram TF-IDF cosine similarity; the score is not exposed as confidence
- Decisions the model must not make: It must not select a doctor for the patient, infer a specialty from symptoms, diagnose, triage urgency, recommend treatment, or affect access to care
- Human review and abstention behavior: The user chooses from named, verified entries; no lexical match returns an empty result

## Data and training

- Dataset card references: [`../datasets/verified-provider-directory.md`](../datasets/verified-provider-directory.md) for runtime directory data; [`../datasets/synthetic-doctor-name-relevance.v1.md`](../datasets/synthetic-doctor-name-relevance.v1.md) for development evaluation only
- Training procedure and parameters: No supervised training. At request time, a scikit-learn character n-gram TF-IDF vectorizer (2–5 character n-grams, word-boundary aware) is fit over current approved doctor display names and cosine similarity ranks them against the entered name query.
- Group/subject split strategy: Not applicable; no labels or learned weights are persisted
- Known leakage risks: Keep patient text and identifiers out of the query path and logs; only the doctor's display name is a model feature

## Evaluation

- Overall metrics and confidence intervals: See `../evaluation/doctor_discovery_synthetic_v1.report.json`; it is a small synthetic benchmark and does not support a real-world performance claim
- Subgroup error analysis: Synthetic query slices cover case, punctuation, typos, diacritics, similar-name collisions, short names, title omission, and no-match abstention; real-world subgroup analysis remains pending
- Calibration and threshold choice: A 0.15 minimum cosine similarity is a conservative development cutoff, not a calibrated confidence score. The synthetic no-match case is used to check abstention; an approved, human-reviewed relevance set is needed to recalibrate before broader use.
- External or temporal validation: An approved, representative relevance set and human review are required before claiming quality beyond a development retrieval baseline
- Known limitations: Character similarity is not semantic understanding; misspellings and similar names can produce misleading ordering

## Operations and privacy

- Input/output schema: Optional doctor-name query plus verified directory entries in; the same `DoctorDirectoryItem` schema out, reordered
- Logging and retention behavior: Do not log raw query text, vectors, or similarity scores; no separate model artifact or query history is stored
- Monitoring plan and review owner: CI runs `python ml/evaluation/monitor_doctor_discovery.py` after ranker or benchmark changes. It compares synthetic metrics, data hash, and source hash with the checked-in reference and emits only aggregate metrics and changed field names. Any drift fails the check for human review; it does not change traffic or use patient data. The monitor is a development control, not production monitoring. The model is disabled by default and disabled in both hosted environment templates. Before enabling it in staging or production, obtain an approved, representative non-patient relevance set, calibrate the threshold, assign a reviewer, and define monitoring thresholds. Owner: MEDCONNECT X project.
- Rollback procedure: Set `DOCTOR_DISCOVERY_RANKING_ENABLED=false` and restart the API; the directory returns to case-insensitive substring matching and alphabetical ordering. Automated tests exercise this fallback. Do not enable production ranking until the approved relevance review and operational monitoring are in place.
