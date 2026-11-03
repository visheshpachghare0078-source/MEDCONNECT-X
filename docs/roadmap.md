# MEDCONNECT X product roadmap

See the [project progress scorecard](project-progress.md) for the current
evidence-based percentage and the fixed 95% completion target.

## Product goal

Build MEDCONNECT X into a trustworthy, accessible, and maintainable care-
coordination product for patients, doctors, and administrators. The roadmap
prioritizes safe workflows, dependable operations, and a strong user experience
before adding more clinical or predictive features.

## Current baseline

The repository contains a Flutter patient/doctor app, a FastAPI modular-monolith
backend, a React administrator dashboard, PostgreSQL migrations, Firebase
notifications, ZEGOCLOUD video calls, and an isolated ML area. Implemented workflows
include account registration and login, doctor verification, doctor discovery,
patient-doctor connections, appointments, text chat, medical-record summaries,
prescription records, notifications, video sessions, privacy-minimized audit
events, and an administrator audit activity view.

This is still a development prototype. Chat uses authenticated WebSockets with
polling fallback in the mobile client, but backend fan-out is process-local;
record summaries and prescription content are database text while medical
attachments are stored in a private object bucket; the mobile application is concentrated in a large
entry-point file; the administrator app has only its core verification and
audit workflows; and the ML name ranker has only a small synthetic evaluation
set. These limits must be addressed before production use with real patient data.

## Delivery stages

### 1. Close the current foundation

- Finish and review the in-progress audit logging, readiness, migration, and CI
  work.
- [x] Give administrators a usable audit-event viewer with bounded filters and
  cursor-based history.
- [x] Record administrator access to the audit feed without storing filter values.
- Expand automated coverage across backend authorization, mobile behavior,
  administrator workflows, migrations, and API contracts.
- [x] Keep local, staging, and production configuration separate; document the
  deploy and rollback steps.
  - [x] Add secret-free staging and production environment templates that direct
    operators to inject real values through separate secret managers.
  - [x] Draft staging recovery, release gates/rollback, and pilot hosting-review
    procedures with explicit evidence fields.
  - [ ] Exercise them in the actual isolated staging environment and obtain
    owner approval for recovery targets and release controls.

### 2. Make the product maintainable

- Split the Flutter entry point into feature screens, typed models, repositories,
  and shared components.
  - [x] Move the existing authentication, patient, doctor, records,
    prescriptions, and chat screens out of `main.dart` into feature files.
  - [x] Separate feature libraries and move API DTOs/data access into typed
    models and repositories.
- Establish shared loading, empty, error, and retry patterns and accessible
  navigation on mobile and web.
- Add stable pagination and request cancellation for growing lists.
- Add API versioning and generated or checked client contracts to reduce drift
  between Flutter, the administrator app, and FastAPI.
  - [x] Commit a deterministic FastAPI OpenAPI snapshot and fail CI when it is
    stale.
  - [x] Generate or validate the Flutter and administrator client bindings
    against that snapshot.

### 3. Raise security and privacy maturity

- [x] Publish an initial repository-based threat model for authentication,
  account roles, care connections, medical records, prescriptions, chat, video,
  notifications, and administration.
- Validate the threat model against the actual pilot hosting, cloud permissions,
  backup setup, and operator processes before using real patient data.
- [x] Add server-side revocation for the current access token on sign-out.
- [x] Add shared database-backed limits for login, registration, and video
  session creation, using hashed identities and configurable windows.
- [x] Extend shared rate limits to doctor-directory queries, chat sends, device
  registration, and administrator audit-feed reads.
- [x] Add email-based account recovery with expiring single-use codes, hashed
  token storage, reset rate limits, and session invalidation after a reset.
- [x] Require TOTP MFA for administrator sign-in, encrypt secrets at rest, and
  provision or recover enrollment through the trusted operator CLI.
- [x] Emit privacy-safe rate-limit threshold events and provide an Nginx
  ingress example with per-IP limits, body caps, and request timeouts.
- Deploy hosted abuse alerts and verify ingress controls in the pilot environment.
- [x] Inventory stored data and document lifecycle and privacy decisions needed
  before real patient data is used.
- Define, approve, and implement consent, export, correction, deletion,
  retention, backup, and incident response workflows for each data type.
- Review encryption, key management, database privileges, audit retention, and
  access monitoring for the deployment environment and target markets.
- Do not claim regulatory compliance until an appropriate independent review
  supports that claim.

### 4. Prepare reliable operations

- Add error reporting, service metrics, alerts, and dependency health monitoring;
  minimal structured privacy-safe request logs and correlation IDs are now in place.
- Prove database backup restoration, migration rollback/recovery, and incident
  runbooks in a staging environment.
- Define deployment gates, staged rollout, secret rotation, and recovery targets.
- Load-test the API and verify database indexes, timeouts, and resource limits.

### 5. Complete high-value user workflows

- Add secure medical-document uploads with private object storage, short-lived
  download links, file validation, and retention controls.
  - [x] Implement backend metadata, content/type checks, accepted-connection
    access, expiring links, and a bounded retention purge command.
  - [x] Add patient upload and patient/connected-doctor list/open controls in
    the mobile app.
  - [x] Scan accepted uploads with a private ClamAV daemon before storage and
    fail closed if scanning is unavailable.
  - [ ] Verify the private bucket, retention choice, scanner health/signatures,
    and scheduled purge in a pilot deployment.
- [x] Add an authenticated participant-only WebSocket endpoint and mobile
  subscriber with reconnect and polling fallback. The single-process broker
  still requires a shared backend before multi-worker deployment.
- Improve doctor discovery with specialty filters and clear provider profiles;
  keep patients in control of every connection and appointment decision.
- Improve onboarding, accessibility, localization, and user-facing privacy
  explanations.

### 6. Build responsible AI/ML capability

- [x] Add a versioned synthetic retrieval benchmark with reproducible metrics,
  source/data hashes, dependency versions, slice metrics, and a no-match check.
- Evaluate the doctor-name retrieval baseline using an approved, human-reviewed
  privacy-safe set of searches and known relevant provider names.
- Add model/data versioning, reproducible training, subgroup evaluation, human
  review, monitoring, and rollback before any model affects a workflow.
- Require an approved task and dataset before processing patient health data.
- Keep diagnosis, urgency triage, treatment, and prescription decisions outside
  product ML unless a separate approved clinical program establishes evidence,
  governance, and required oversight.

## Release gate

Do not call a build production-ready until it has:

- Reviewed threat model and privacy/data-lifecycle decisions.
- Passing backend, mobile, administrator, migration, and API-contract checks in
  CI.
- Staging deployment with tested backups, restore, alerting, and rollback.
- Explicitly approved data handling and support processes for the target market.
- Human-reviewed release notes and operational ownership for incidents.

## Working rule

Deliver small vertical slices. Each slice should include the user workflow, API
contract, access control, privacy impact, operational behavior, documentation,
and automated coverage before moving on to the next stage.
