# MEDCONNECT X threat model

**Status:** repository-level threat assessment for the secure startup pilot.
Deployment-specific verification remains tracked in the production security
review and is required before real patient data is used.

## Scope and assumptions

This model covers the Flutter patient/doctor app, React administrator dashboard,
FastAPI API, PostgreSQL database, configured SMTP password recovery, ZEGOCLOUD video
integration, Firebase notifications, and the doctor-verification workflow. It
describes the code and configuration in this repository. Production network
controls, cloud account permissions, backup settings, operator practices, and
legal requirements have not been independently verified.

The current product is a development prototype. Use synthetic data until the
deployment-specific open items in this document have owners and evidence.

### Threat actors

- An unauthenticated attacker attempting account takeover, service abuse, or
  denial of service.
- An authenticated patient or doctor attempting to access another person's
  records or exceed an established care connection.
- A compromised or malicious administrator attempting unauthorized review or
  access to operational data.
- A compromised client, service credential, external provider, or hosting
  account exposing data or disrupting care workflows.
- An insider with database or cloud-owner privileges who can bypass application
  controls.

The model assumes users protect their own devices, trusted operators control
production credentials, external providers enforce their account security, and
the host supplies correctly configured TLS, network boundaries, encryption,
backups, and access logs. These are explicit assumptions, not verified facts;
the production security review records the evidence required for each.

## Assets and trust boundaries

| Asset | Sensitivity | Examples |
| --- | --- | --- |
| Account credentials and sessions | High | Password hashes, JWT signing secret, bearer tokens, one-time recovery codes |
| Patient care data | High | Record notes, prescriptions, chat, appointments, connection history |
| Provider identity data | High | Doctor license number, region, verification decisions |
| Service credentials | High | Database URL, ZEGOCLOUD credentials, Firebase service account, MFA encryption key |
| Push identifiers | Medium | Firebase device tokens associated with user accounts |
| Audit metadata | Medium | Actor, action, resource type, opaque resource ID, timestamp |
| Doctor directory data | Lower | Approved provider names, specialties, and an optional bio explicitly marked public |

```mermaid
flowchart LR
  Patient[Patient / doctor app] -->|Bearer token, care data| API[FastAPI API]
  Admin[Administrator browser] -->|Bearer token, review and audit queries| API
  Operator[Trusted operator CLI] -->|Admin provisioning| DB[(PostgreSQL)]
  API -->|Persistence| DB
  API -->|Short-lived password recovery code| SMTP[Configured mail service]
  API -->|Appointment-scoped room identifier| ZEGOCLOUD[ZEGOCLOUD video rooms]
  API -->|Generic event notification| FCM[Firebase Cloud Messaging]
```

The client-to-API boundary carries credentials and health information. The
API-to-database boundary contains stored health information and service access.
The API-to-provider boundaries carry provider credentials, limited call and
notification data, and one-time password recovery codes. Production TLS, proxy
configuration, database network isolation, and cloud IAM are hosting assumptions
that still need confirmation.

## Threats and current treatment

| Threat | Existing controls in the repository | Remaining exposure and pilot action | Priority |
| --- | --- | --- | --- |
| Credential stuffing or password guessing | Passwords use salted PBKDF2-SHA256; public registration cannot create administrators. Shared database-backed limits cover login, registration, reset requests, and reset confirmations. Password recovery uses expiring single-use token digests and invalidates all sessions when completed. Administrator sign-in also requires replay-protected TOTP. Threshold events use window-scoped HMAC identities. | Hosted alerts are not configured. Verify trusted proxy ranges and ingress limits; add provider-level volumetric protection before launch. | High |
| Stolen or replayed bearer token | Access tokens expire after 60 minutes; each has a unique ID; sign-out stores a revocation record checked by authenticated requests. Client tokens are held in memory. | A copied token remains usable until expiry if sign-out cannot reach the API. Require HTTPS, protect devices, configure secret rotation, and consider administrator MFA and shorter sessions. | High |
| Cross-patient data access | API services check roles, ownership, appointment participation, and accepted care connections before sharing records, chat, or prescriptions. Missing resources are generally returned without revealing another user's resource. | Authorization regressions could expose health information. Require focused authorization review and automated checks in CI before a pilot. | High |
| Compromised or misused administrator account | Admin endpoints require the `admin` role; admin provisioning is performed through a trusted CLI; login requires replay-protected TOTP; authenticator secrets are encrypted at rest; review actions, MFA provisioning, and audit-feed reads are recorded. | Separate least-privilege admin roles and ongoing abuse monitoring are absent. Protect the MFA encryption key and deliver provisioning secrets over a secure operator-controlled channel. | High |
| Exposure of database, backups, or exports | Sensitive workflows create privacy-minimized audit events; credentials are configured outside source control. | Records, prescriptions, and chat are stored as database text. Encryption at rest, key access, backup/export access, retention, and restore controls depend on deployment configuration and are not verified here. Validate those controls and define data lifecycle procedures. | High |
| Unauthorized access or malicious content in medical-document files | The API authorizes patient-owned uploads and current connected-doctor reads, checks MIME plus file signatures, scans accepted bytes with a private ClamAV daemon before storage, stores random object keys in a private Supabase bucket, and issues short-lived signed links after access checks. Scanner outages fail closed; malware rejections create a privacy-minimized audit event. | The service-role key bypasses Storage RLS and must remain server-only. The bucket, scanner health/signature freshness, retention period, scheduled cleanup, cache behavior, and production access controls need deployment verification before real documents are used. | High |
| Malicious or incorrect doctor verification | Doctors can submit license proof to private storage; only administrators can request short-lived proof links and review requests; uploads and link creation are audited; unverified doctors cannot accept care connections. | The process for checking license authenticity, identity, and issuing-region rules is not defined in code. Document the human review procedure and evidence requirements, and decide a retention period for proof files. | High |
| Audit record alteration or incomplete visibility | Audit events omit clinical text and credentials. Migration `0003` installs triggers against ordinary updates/deletes. Administrator audit-feed reads now create metadata-only events. | Database owners can change schema or disable triggers. Retention and alerting are undefined. Restrict database ownership, monitor writes, and set an independent retention/export policy. | Medium |
| Video credential or room misuse | Backend-issued room identifiers are scoped to appointment rooms and access is checked before joining. | Keep the ZEGOCLOUD App Sign out of source control, rotate it through the secret manager, and verify provider access controls and logging before pilot use. | Medium |
| Health information in push notifications | Visible FCM messages are generic; payload data contains event codes rather than chat or medication content. | Device tokens are sensitive identifiers and delivery failure cleanup is limited. Keep notification copy generic and review token storage/retention and Firebase access. | Medium |
| Abuse of costly or high-volume operations | Login, registration, password-reset requests, and reset confirmations have shared IP limits; per-user limits cover directory queries, chat sends, device registration, video-session creation, and admin audit-feed reads. A privacy-safe threshold event and Nginx ingress example are in the repository. Video calls also require an accepted connection, confirmed appointment, participant membership, and allowed time window; list routes generally bound result sizes. | Deploy and verify ingress controls, hosted alerts, and external-provider cost alerts; use provider-level DDoS controls for volumetric attacks. | High |
| Availability loss or unrecoverable data | Liveness and database readiness endpoints exist; Alembic migrations are used outside development. API requests now emit minimal structured logs with a response correlation ID and duration. | Backup restoration, migration recovery, alerting, load limits, and recovery objectives have not been demonstrated. Run and record a staging restore and rollback exercise before launch. | High |
| Unapproved clinical inference | The current ranker searches verified doctor names and does not make clinical decisions. | Keep patient health data out of model training/inference until a separately approved purpose, dataset, evaluation, and human oversight plan exists. | Medium |

## Pilot security gates

Before a pilot handles real patient data:

1. Confirm HTTPS termination, trusted proxy behavior, allowed origins, database
   network access, cloud IAM, secrets storage, key rotation, and backup encryption
   in the actual hosting environment.
2. Confirm the configured SMTP reset flow, then deploy authentication rate limits
   and abuse monitoring for login, registration, recovery, and provider-costing
   endpoints. Select limits with expected shared clinic and household networks
   in mind.
3. Verify SMTP delivery and account recovery in the deployed environment. Review
   administrator MFA, provisioning, and removal procedures; decide how
   administrator access is monitored.
4. Add and run CI authorization checks for cross-user, revoked-connection,
   revoked-session, and administrator-only access.
5. Define consent, data correction/export/deletion, retention, incident response,
   audit retention, backup restoration, and support ownership for the target
   market.
6. Have a qualified reviewer assess applicable privacy, security, and healthcare
   requirements. This repository model does not establish regulatory compliance.

Revisit this model after material changes to identity, data flows, hosting,
external providers, or the AI/ML scope.
