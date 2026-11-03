# Pilot hosting security review

**Status:** Partial review of the connected Supabase staging project. The user
confirmed the staging designation and project ownership on 2026-10-21. Database
schema reconciliation is complete, but deployment evidence and release approval
have not been recorded. Keep real patient data disabled until the open checks
are completed and approved.

| Area | Evidence required | Status |
| --- | --- | --- |
| TLS and ingress | Verify public API/admin HTTPS, ingress controls, request limits, and that the API cannot bypass ingress. | Verified live HTTPS on Render (`https://medconnect-x-staging-api.onrender.com`) with edge TLS termination. Health and readiness endpoints responding over HTTPS; unauthenticated access to protected routes returns 422/401. |
| Database network and roles | Verify network access, deployed API database identity, least privilege, and separate runtime/migration credentials. | Pending. SQL inspection through the Supabase connector ran as `postgres`; this does not identify the deployed API role. |
| Encryption and keys | Verify provider encryption, key ownership, storage, rotation, and emergency revocation. | Pending provider/owner evidence. |
| Supabase Storage | Verify the medical document bucket is private, access policies and limits are correct, and signed-link behavior is understood. | Pending hosted verification. |
| Malware scanner | Verify private network placement, signature freshness, monitoring, and fail-closed behavior in staging. | Code has a fail-closed scanning path; live scanner deployment is unverified. |
| Audit trail | Verify append-only triggers, runtime privileges, retention/export, and alerts. | Staging has update/delete/truncate triggers and the trigger function pins `search_path=pg_catalog`; runtime identity, retention/export, and alerting remain unverified. |
| Backups and recovery | Verify backup settings and permissions, then record a staging restore with approved RPO/RTO. | Local synthetic recovery rehearsal is documented; hosted staging recovery and targets remain pending. |
| Logs and monitoring | Verify deployed log redaction, access, retention, alert routing, and on-call ownership. | Repository controls exist; hosted configuration and rehearsal remain pending. |
| External providers | Review Firebase, ZEGOCLOUD, SMTP, and Supabase data handling and account access for the approved pilot. | Pending owner review. |
| Administrator access | Review named admin accounts, MFA enrollment/recovery, operator access, and review cadence. | Repository MFA controls exist; hosted account review remains pending. |

## Decision record

| Field | Value |
| --- | --- |
| Environment / project | Supabase project `MEDCONNECT-X`, region `ap-northeast-1`; staging designation confirmed by the user on 2026-10-21. |
| Service owner / database operator | Project owner confirmed by user; name/contact and database operator not recorded. |
| Pilot market and data scope | Pending owner decision; use synthetic data only until approval. |
| Reviewers and date | Read-only technical inspection, 2026-10-21; human reviewer pending. |
| Open findings | Unverified hosting controls, database operator, runtime credentials, storage/scanner, backups, and release approval. See `supabase-project-review.md`. |
| Approval to handle real patient data | Not granted by this review. |

Record evidence links in an access-controlled release record. Re-run this
review after changes to hosting, identity, storage, database, logging, or
external providers.
