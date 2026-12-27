# MEDCONNECT X data lifecycle and privacy decisions

**Status:** repository-based inventory and decision draft. This is not a user
privacy notice, a legal retention schedule, or evidence of regulatory compliance.
The product owner and qualified privacy/security reviewers must approve the open
decisions for the pilot market before real patient data is collected.

## Current data inventory

| Data | Current purpose and access | Current storage / lifecycle evidence |
| --- | --- | --- |
| Account identifiers | Authentication, profile, and role-based access for patients, doctors, and administrators. | `users` stores email, display name, role, password hash, and creation time. Passwords are salted PBKDF2 hashes. No self-service account deletion flow exists. |
| User profile | Display name, specialty, biography, and phone number for care coordination. A doctor biography appears in discovery only when the doctor explicitly opts in. | `profiles`; profile update exists and `bio_public` defaults to false. A complete user export/correction workflow is not provided. |
| Provider verification | Review a provider's specialty, license number/region, and uploaded license proof before directory inclusion. | Credential fields and review decisions are in `doctor_verifications`; proof files are in the private Supabase Storage bucket and can be linked only by administrators. No retention/deletion schedule exists for verification evidence. |
| Care connections | Record a patient's request, provider decision, consent state, and later revocation. | `care_connections`; participant IDs and decision timestamps are retained. Revocation blocks access but does not erase linked care history. |
| Appointments | Schedule care visits and record participant decisions and cancellations. | `appointments`; patient/doctor IDs, appointment times, status, and decision timestamps are stored. No retention schedule exists. |
| Chat messages | Support text communication within an accepted care connection. | `chat_messages`; message bodies are database text and remain after a connection is revoked. No edit/delete/export workflow exists. |
| Medical records | Let patients record health summaries and attach private files for their current doctors. | `medical_records` stores text; `medical_record_documents` stores metadata and expiry timestamps while bytes live in a private Supabase Storage bucket. Uploads are limited to PDF/JPEG/PNG and 20 MiB by default and pass through ClamAV before storage; scanner failure blocks the upload. A bounded purge CLI removes expired objects and returns a failure status if any storage deletion fails. The retention period must be reviewed and configured outside development. Correction/deletion and deployment verification remain absent. |
| Experimental chest X-ray studies | Let an approved connected doctor request research-only model outputs and let an approved radiologist save an independent final interpretation. | `xray_studies` stores supported model scores, review data, opaque private image key, and expiry; original JPEG/PNG bytes use the existing private medical-document bucket and ClamAV scan. `XRAY_SCREENING_RETENTION_DAYS` must be positive before the feature can run; the bounded document purge also removes expired X-ray objects/studies. Access exports contain study metadata and interpretations but never storage keys or temporary URLs. Feature is disabled by default and hard-disabled in production; weight terms and a clinical-data lifecycle are not verified. Do not use real patient images pending approved policy and safeguards. |
| Prescription records | Let doctors record medication instructions and patients review their history. | `prescriptions`; medication details and instructions are database text. This is not e-prescribing. No correction/deletion workflow exists. |
| Push identifiers | Route generic event notifications to the user's registered devices. | `device_tokens`; Firebase registration token is stored against a user. The user can unregister a device; there is no general account deletion workflow. |
| Audit events | Provide security and operational accountability for sensitive actions. | `audit_events` stores actor, action, resource type/opaque ID, and time, not clinical content. Events are append-only at application level; deleting a user clears the actor foreign key and preserves the event. |
| Session revocation | Reject a signed-out access token until its expiry or reject all prior sessions after a password reset. | `revoked_access_tokens` stores the random token ID, optional user ID, expiry, and revocation time. The user's auth-token version changes after recovery. Expired revocation rows are pruned on logout activity; no scheduled cleanup job exists. |
| Password recovery | Let an account owner regain access after proving control of the registered email address. | `password_reset_tokens` stores only an HMAC digest, user ID, expiry, and use time. The plaintext code is delivered by configured SMTP, defaults to a 30-minute lifetime, and is invalidated after use or delivery failure. Expired rows are deleted when another reset is requested; no scheduled cleanup exists. |
| Administrator MFA | Require a second factor for administrator access. | `users.mfa_secret_encrypted` stores a Fernet-encrypted TOTP seed; the encryption key is deployment configuration. `mfa_last_totp_step` prevents reuse of a code. Operators provision or replace seeds through the CLI and deliver each seed once. |
| Rate-limit counters | Enforce configured authentication, recovery, directory, chat, device, video, and audit-read limits. | `rate_limit_buckets` stores HMAC identity hashes, scope, bucket time, and count. Old buckets are periodically pruned after the 24-hour window. Raw client IP addresses are not stored. |
| Video and notifications | Connect appointment participants and notify users of care events. | The API validates the appointment and returns an appointment-scoped ZEGOCLOUD room ID; generic event messages are sent to Firebase. The backend does not persist call tokens. Provider-side retention and access settings remain to be reviewed. |
| ML directory inputs | Rank explicit provider-name searches. | The ranker uses verified provider names and specialties. It does not use patient records, chat, prescriptions, or symptoms. |

## Required user and operator workflows

| Workflow | Current state | Required design before pilot |
| --- | --- | --- |
| Notice and consent | Connection acceptance represents a care-sharing decision; it is not a complete privacy notice or processing-consent system. | Explain data categories, purposes, recipients, external providers, user choices, and support contact in plain language. Record the applicable consent/notice version and event where required by the approved policy. |
| Access and export | Authenticated patients and doctors can submit an access request and view its handling status; administrators can review and resolve the minimal request record. A full data export is not generated yet. | Define the complete export contents, identity re-verification, delivery protection, expiry, and completion evidence before enabling fulfillment. |
| Correction | Authenticated patients and doctors can submit a correction request and view status; administrators can review and resolve the request record. Clinical values are not changed through this workflow. | Define how to identify the affected record, preserve the original and corrected values, review clinical corrections, and notify affected participants without silently rewriting history. |
| Account deletion | Authenticated patients and doctors can submit a deletion request and view status; administrators can review and resolve the request record. Accounts and associated records are not deleted automatically. | Define identity verification and consequences for active connections, appointments, messages, records, prescriptions, device tokens, provider credentials, audit records, backups, and external providers. Implement approved deletion/de-identification consistently and record completion. |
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
