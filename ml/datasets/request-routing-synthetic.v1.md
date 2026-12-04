# Request routing examples - synthetic v1

## Summary

- Dataset ID: `medconnect-request-routing-synthetic-v1`
- Type: hand-authored synthetic text; no patient or production messages
- Intended purpose: develop and demonstrate a non-clinical support-request category classifier
- Repository implementation: `backend/app/ml/request_category_data.py`
- Training examples: 80 (20 per category)
- Held-out evaluation examples: 16 (4 per category)

## Categories

- `appointment_change`: booking, rescheduling, or cancellation support
- `records_documents`: finding, uploading, or downloading records and attachments
- `account_connection`: login, profile, or doctor-connection support
- `prescription_records`: finding an existing prescription or medication note only

## Limitations

Examples were written by project contributors and are small, English-only, and
not representative of real patients, language variation, or clinic operations.
The evaluation phrases are also synthetic and hand-written. Scores from this
dataset are development checks only. They must not be presented as measured
real-world accuracy or as evidence that automatic routing is safe.

Do not add patient messages here. Real examples require a documented lawful and
ethical basis, privacy review, de-identification, human label review, and an
approved data-access process. Keep an independent evaluation set that is not
used to fit or tune the model.
