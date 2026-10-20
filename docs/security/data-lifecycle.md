# MEDCONNECT X data lifecycle and privacy decisions

**Status:** repository-based inventory and decision draft. This is not a user
privacy notice, a legal retention schedule, or evidence of regulatory compliance.
The product owner and qualified privacy/security reviewers must approve the open
decisions for the pilot market before real patient data is collected.

## Current data inventory

| Data | Current purpose and access | Current storage / lifecycle evidence |
| --- | --- | --- |
| Account identifiers | Authentication, profile, and role-based access for patients, doctors, and administrators. | `users` stores email, display name, role, password hash, and creation time. Passwords are salted PBKDF2 hashes. No self-service account deletion flow exists. |
| User profile | Display name, specialty, biography, and phone number for care coordination and directory display. | `profiles`; profile update exists. A complete user export/correction workflow is not provided. |
| Provider verification | Review a provider's specialty and submitted license number/region before directory inclusion. | `doctor_verifications`; pending/approved requests and reviewer notes are retained in the database. Review is administrator-only. No retention/deletion schedule exists. |
| Care connections | Record a patient's request, provider decision, consent state, and later revocation. | `care_connections`; participant IDs and decision timestamps are retained. Revocation blocks access but does not erase linked care history. |
| Appointments | Schedule care visits and record participant decisions and cancellations. | `appointments`; patient/doctor IDs, appointment times, status, and decision timestamps are stored. No retention schedule exists. |
| Chat messages | Support text communication within an accepted care connection. | `chat_messages`; message bodies are database text and remain after a connection is revoked. No edit/delete/export workflow exists. |
| Medical records | Let patients record health summaries for their current doctors. | `medical_records`; title, category, date, and notes are database text. No file upload, correction, or deletion workflow exists. |
| Prescription records | Let doctors record medication instructions and patients review their history. | `prescriptions`; medication details and instructions are database text. This is not e-prescribing. No correction/deletion workflow exists. |
| Push identifiers | Route generic event notifications to the user's registered devices. | `device_tokens`; Firebase registration token is stored against a user. The user can unregister a device; there is no general account deletion workflow. |
| Audit events | Provide security and operational accountability for sensitive actions. | `audit_events` stores actor, action, resource type/opaque ID, and time, not clinical content. Events are append-only at application level; deleting a user clears the actor foreign key and preserves the event. |
| Session revocation | Reject a signed-out access token until its expiry. | `revoked_access_tokens` stores the random token ID, optional user ID, expiry, and revocation time. Expired rows are pruned on logout activity; no scheduled cleanup job exists. |
| Rate-limit counters | Enforce configured login, registration, and video-session limits. | `rate_limit_buckets` stores HMAC identity hashes, scope, bucket time, and count. Old buckets are periodically pruned after the 24-hour window. Raw client IP addresses are not stored. |
| Video and notifications | Connect appointment participants and notify users of care events. | The API sends private, time-bounded room/token requests to Daily and generic event messages to Firebase. The backend does not persist Daily join tokens. Provider-side retention and access settings remain to be reviewed. |
| ML directory inputs | Rank explicit provider-name searches. | The ranker uses verified provider names and specialties. It does not use patient records, chat, prescriptions, or symptoms. |

## Required user and operator workflows

| Workflow | Current state | Required design before pilot |
| --- | --- | --- |
| Notice and consent | Connection acceptance represents a care-sharing decision; it is not a complete privacy notice or processing-consent system. | Explain data categories, purposes, recipients, external providers, user choices, and support contact in plain language. Record the applicable consent/notice version and event where required by the approved policy. |
| Access and export | Users can read selected records through product screens and APIs. There is no comprehensive export. | Define an authenticated export covering each user's own profile, connections, appointments, chat, records, prescriptions, and available audit metadata. Verify identity, record the request, protect the generated file, and expire it after delivery. |
| Correction | Users can update profile fields. Clinical summaries and prescription instructions do not have a correction workflow. | Define who can request a correction, how the original and corrected values are represented, who can review it, and how affected participants are notified without silently rewriting history. |
| Account deletion | No account deletion endpoint or operator procedure exists. | Define identity verification and consequences for active connections, appointments, messages, records, prescriptions, device tokens, provider credentials, audit records, backups, and external providers. Implement deletion or approved de-identification consistently and record completion. |
| Retention and disposal | No approved retention schedule exists for clinical, identity, provider, audit, or backup data. | Set category-specific periods and legal holds with the target-market reviewer. Define automated deletion, backup expiry, external-provider deletion, and evidence of completion. Do not infer a period from database defaults. |
| Access review | Role and care-connection checks limit many API reads. | Review privileged accounts and service credentials periodically; investigate unusual access and review admin audit-feed access. Assign an operator and cadence. |
| Incident response | No operational runbook exists. | Define severity, on-call owner, containment and credential rotation steps, evidence preservation, decision authority, user/provider communication, and post-incident review. Set notification deadlines with qualified reviewers for the target market. |
| Backup and restore | Backup behavior is determined by the deployment provider; no restore evidence is committed. | Define backup access, encryption, retention, and deletion behavior. Run a staging restore and verify both recoverability and that expired/deleted data is not retained indefinitely. |

## Approval record needed

Before real patient data is used, attach an approved decision record for:

1. Pilot market, user groups, data-controller/operator responsibilities, and
   approved purposes.
2. Consent/notice language and how version acceptance is recorded.
3. Export, correction, account deletion, and post-connection data access rules.
4. Retention periods and deletion behavior for each inventory row, including
   audit data, backups, and external services.
5. Incident ownership and response procedure.
6. Database encryption, access privileges, key management, backup controls, and
   provider access/retention settings.

Until these decisions are approved and implemented, use synthetic data only.
Revisit this document whenever stored fields, integrations, product purpose, or
target markets change.
