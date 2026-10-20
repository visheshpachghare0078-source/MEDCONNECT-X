# Pilot hosting security review

**Status:** review checklist; no hosting environment has been assessed here.
Complete this review against the actual pilot project before enabling real
patient data. Record the owner, evidence link, review date, finding, and
resolution for every row. Do not treat a checked repository example as evidence
that a hosted control is enabled.

| Area | Review evidence to collect | Status / owner / evidence |
| --- | --- | --- |
| TLS and ingress | Public API and admin origins use HTTPS; ingress forwards only the documented headers; request size, timeout, and IP limits are active; the API is not exposed around ingress. | Pending |
| Database network | Production database is not publicly reachable; API identity has only required privileges; migration credentials are separate from runtime credentials; access is attributable and reviewed. | Pending |
| Encryption and keys | Confirm database/storage encryption at rest and TLS in transit with the provider. Identify each key owner, storage location, access policy, rotation procedure, and emergency revocation step. | Pending |
| Supabase Storage | Confirm the medical-record bucket is private, object size/MIME limits match the API, no public or client write policy exists, and only the API secret key can access objects. Inspect Storage/CDN caching for signed-link revocation behavior. | Pending |
| Malware scanner | Confirm ClamAV is on a private network, its TCP port is not public, memory limits are sufficient, signature updates are current and observable, and an outage makes uploads/readiness fail closed. | Pending |
| Audit trail | Confirm runtime roles cannot change or truncate audit records; identify database owners who can change triggers; configure protected retention/export and alert on audit-write or ingestion failures. | Pending |
| Backups | Confirm encryption, access, retention, deletion, and restore permissions. Ensure backup expiry aligns with approved data lifecycle decisions and legal holds. | Pending |
| Logs and monitoring | Confirm request logs contain no body, query values, bearer token, signed URL, or raw IP; configure access control, retention, alert routing, and on-call ownership. | Pending |
| External providers | Review Firebase, Daily, SMTP, and Supabase data handling, account access, retention, region, and incident contacts against the approved pilot market and purpose. | Pending |
| Administrator access | Review named admin accounts, MFA enrollment/recovery, CLI access, secret handling, and periodic access review owner/cadence. | Pending |

## Decision record

| Field | Value |
| --- | --- |
| Environment / project identifier | Pending |
| Pilot market and data scope | Pending; use synthetic data until approved |
| Reviewers and date | Pending |
| Open high-risk findings and owner | Pending |
| Approval to handle real patient data | Not granted by this repository checklist |

Re-run the checklist after a hosting, identity, storage, database, logging, or
external-provider change. Keep evidence in an access-controlled location and
link only to evidence the intended reviewers are allowed to see.
