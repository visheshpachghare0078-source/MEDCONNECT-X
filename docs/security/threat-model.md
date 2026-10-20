# MEDCONNECT X threat model

**Status:** initial repository-based model for the secure startup pilot. Review it
again against the actual hosting, identity, and support setup before any real
patient data is used.

## Scope and assumptions

This model covers the Flutter patient/doctor app, React administrator dashboard,
FastAPI API, PostgreSQL database, Daily video integration, Firebase notifications,
and the doctor-verification workflow. It describes the code and configuration in
this repository. Production network controls, cloud account permissions, backup
settings, operator practices, and legal requirements have not been independently
verified.

The current product is a development prototype. Use synthetic data until the
deployment-specific open items in this document have owners and evidence.

## Assets and trust boundaries

| Asset | Sensitivity | Examples |
| --- | --- | --- |
| Account credentials and sessions | High | Password hashes, JWT signing secret, bearer tokens |
| Patient care data | High | Record notes, prescriptions, chat, appointments, connection history |
| Provider identity data | High | Doctor license number, region, verification decisions |
| Service credentials | High | Database URL, Daily API key, Firebase service account |
| Push identifiers | Medium | Firebase device tokens associated with user accounts |
| Audit metadata | Medium | Actor, action, resource type, opaque resource ID, timestamp |
| Doctor directory data | Lower | Approved provider names and specialties used by name search |

```mermaid
flowchart LR
  Patient[Patient / doctor app] -->|Bearer token, care data| API[FastAPI API]
  Admin[Administrator browser] -->|Bearer token, review and audit queries| API
  Operator[Trusted operator CLI] -->|Admin provisioning| DB[(PostgreSQL)]
  API -->|Persistence| DB
  API -->|Private room and short-lived join token| Daily[Daily]
  API -->|Generic event notification| FCM[Firebase Cloud Messaging]
```

The client-to-API boundary carries credentials and health information. The
API-to-database boundary contains stored health information and service access.
The API-to-provider boundaries carry provider credentials and limited call or
notification data. Production TLS, proxy configuration, database network
isolation, and cloud IAM are hosting assumptions that still need confirmation.

## Threats and current treatment

| Threat | Existing controls in the repository | Remaining exposure and pilot action | Priority |
| --- | --- | --- | --- |
| Credential stuffing or password guessing | Passwords use salted PBKDF2-SHA256; public registration cannot create administrators. Shared database-backed limits now cover login and registration by hashed client IP. | Abuse monitoring, account recovery, and administrator MFA remain absent. Configure trusted proxy ranges and add ingress-level volumetric protection before launch. | High |
| Stolen or replayed bearer token | Access tokens expire after 60 minutes; each has a unique ID; sign-out stores a revocation record checked by authenticated requests. Client tokens are held in memory. | A copied token remains usable until expiry if sign-out cannot reach the API. Require HTTPS, protect devices, configure secret rotation, and consider administrator MFA and shorter sessions. | High |
| Cross-patient data access | API services check roles, ownership, appointment participation, and accepted care connections before sharing records, chat, or prescriptions. Missing resources are generally returned without revealing another user's resource. | Authorization regressions could expose health information. Require focused authorization review and automated checks in CI before a pilot. | High |
| Compromised or misused administrator account | Admin endpoints require the `admin` role; admin provisioning is performed through a trusted CLI; review actions are audited. | No MFA or separate least-privilege admin roles exist. Audit-feed reads are not currently recorded as events. Add stronger admin authentication and record/monitor sensitive admin reads. | High |
| Exposure of database, backups, or exports | Sensitive workflows create privacy-minimized audit events; credentials are configured outside source control. | Records, prescriptions, and chat are stored as database text. Encryption at rest, key access, backup/export access, retention, and restore controls depend on deployment configuration and are not verified here. Validate those controls and define data lifecycle procedures. | High |
| Malicious or incorrect doctor verification | Only administrators can review verification requests; queue reads and review decisions create audit events; unverified doctors cannot accept care connections. | The process for checking license authenticity, identity, and issuing-region rules is not defined in code. Document the human review procedure and evidence requirements. | High |
| Audit record alteration or incomplete visibility | Audit events omit clinical text and credentials. Migration `0003` installs triggers against ordinary updates/deletes. Administrator audit-feed reads now create metadata-only events. | Database owners can change schema or disable triggers. Retention and alerting are undefined. Restrict database ownership, monitor writes, and set an independent retention/export policy. | Medium |
| Video credential or room misuse | Rooms are private, participant-limited, appointment-scoped, and time-bounded. Tokens are short-lived and generated server-side. | Provider credentials and deployment logs must remain private; validate production Daily account settings and ensure tokens/responses never enter logs or analytics. | Medium |
| Health information in push notifications | Visible FCM messages are generic; payload data contains event codes rather than chat or medication content. | Device tokens are sensitive identifiers and delivery failure cleanup is limited. Keep notification copy generic and review token storage/retention and Firebase access. | Medium |
| Abuse of costly or high-volume operations | Login and registration have shared IP limits; per-user limits cover directory queries, chat sends, device registration, video-session creation, and admin audit-feed reads. Video calls also require an accepted connection, confirmed appointment, participant membership, and allowed time window; list routes generally bound result sizes. | Account recovery is not implemented. Add ingress-level request-size/volume controls, rate-limit reset attempts, and monitor external-provider costs. | High |
| Availability loss or unrecoverable data | Liveness and database readiness endpoints exist; Alembic migrations are used outside development. API requests now emit minimal structured logs with a response correlation ID and duration. | Backup restoration, migration recovery, alerting, load limits, and recovery objectives have not been demonstrated. Run and record a staging restore and rollback exercise before launch. | High |
| Unapproved clinical inference | The current ranker searches verified doctor names and does not make clinical decisions. | Keep patient health data out of model training/inference until a separately approved purpose, dataset, evaluation, and human oversight plan exists. | Medium |

## Pilot security gates

Before a pilot handles real patient data:

1. Confirm HTTPS termination, trusted proxy behavior, allowed origins, database
   network access, cloud IAM, secrets storage, key rotation, and backup encryption
   in the actual hosting environment.
2. Deploy authentication rate limits and abuse monitoring for login, registration,
   and provider-costing endpoints. Select limits with expected shared clinic and
   household networks in mind.
3. Review administrator MFA, account recovery, provisioning, and removal
   procedures; decide how administrator access is monitored.
4. Add and run CI authorization checks for cross-user, revoked-connection,
   revoked-session, and administrator-only access.
5. Define consent, data correction/export/deletion, retention, incident response,
   audit retention, backup restoration, and support ownership for the target
   market.
6. Have a qualified reviewer assess applicable privacy, security, and healthcare
   requirements. This repository model does not establish regulatory compliance.

Revisit this model after material changes to identity, data flows, hosting,
external providers, or the AI/ML scope.
