# Dataset card: verified provider directory

## Identity and provenance

- Dataset name and version: MEDCONNECT X approved doctor directory; live application records
- Source and citation: `User.full_name` and the latest approved `DoctorVerification` record in the application database
- License and permitted uses: Internal provider discovery only, subject to the platform's directory and privacy policies
- Collection dates and geography: Records are created and maintained by MEDCONNECT X; geography is not used by this ranker
- Data owner / approval contact: MEDCONNECT X project owner; confirm operational approval before non-development deployment

## Intended use

- Proposed task: Rank verified directory entries against a patient-entered doctor-name query
- Intended users: Signed-in patients and doctors using the verified-doctor directory
- Explicitly excluded uses: Symptom interpretation, specialty inference, diagnosis, urgency triage, treatment, prescription selection, credential review, or deciding who may access care
- Consent or approval basis: Uses only fields already exposed in the authenticated verified-doctor directory; this card does not authorize secondary use of patient data

## Contents

- Population and inclusion criteria: Doctors with an approved verification record
- Exclusion criteria: Unverified, pending, and rejected doctor records
- Unit of analysis: One current approved doctor-directory entry
- Features and label definitions: Doctor display name is used for lexical similarity; no labels are used
- Missingness and known data quality issues: Empty display names use the directory fallback `Doctor`; names may contain spelling variants or diacritics

## Privacy and handling

- De-identification method and residual risks: Names identify providers and are not de-identified; use is restricted to the existing authenticated directory
- Local storage location and access controls: Existing application database and authenticated doctor-directory endpoint
- Retention and deletion plan: Follows source directory record lifecycle; no separate model copy is stored
- Fields that must never enter model features or logs: Patient names, symptoms, medical records, chat text, credentials, email addresses, license numbers, and raw search queries in logs

## Evaluation notes

- Subject/group key used for split isolation: Not applicable; this is a request-time retrieval baseline with no train/test split
- Time-based or external validation needed: Curated relevance judgments are needed before making quality claims
- Known population gaps and likely sources of bias: Similar names can be confused; name spelling, script, and transliteration may affect ranking
