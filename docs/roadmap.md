# MEDCONNECT X product roadmap

## Product goal

Build MEDCONNECT X into a trustworthy, accessible, and maintainable care-
coordination product for patients, doctors, and administrators. The roadmap
prioritizes safe workflows, dependable operations, and a strong user experience
before adding more clinical or predictive features.

## Current baseline

The repository contains a Flutter patient/doctor app, a FastAPI modular-monolith
backend, a React administrator dashboard, PostgreSQL migrations, Firebase
notifications, Daily video calls, and an isolated ML area. Implemented workflows
include account registration and login, doctor verification, doctor discovery,
patient-doctor connections, appointments, text chat, medical-record summaries,
prescription records, notifications, video sessions, and privacy-minimized audit
events.

This is still a development prototype. Chat uses polling; record and prescription
content is stored as database text; the mobile application is concentrated in a
large entry-point file; the administrator app currently focuses on doctor
verification; and the ML name ranker has no relevance-labeled evaluation set.
These limits must be addressed before production use with real patient data.

## Delivery stages

### 1. Close the current foundation

- Finish and review the in-progress audit logging, readiness, migration, and CI
  work.
- Give administrators a usable audit-event viewer with bounded filters and
  cursor-based history.
- Expand automated coverage across backend authorization, mobile behavior,
  administrator workflows, migrations, and API contracts.
- Keep local, staging, and production configuration separate; document the
  deploy and rollback steps.

### 2. Make the product maintainable

- Split the Flutter entry point into feature screens, typed models, repositories,
  and shared components.
- Establish shared loading, empty, error, and retry patterns and accessible
  navigation on mobile and web.
- Add stable pagination and request cancellation for growing lists.
- Add API versioning and generated or checked client contracts to reduce drift
  between Flutter, the administrator app, and FastAPI.

### 3. Raise security and privacy maturity

- Complete a threat model for authentication, account roles, care connections,
  medical records, prescriptions, chat, video, notifications, and administration.
- Add session revocation and account recovery; evaluate rate limits and abuse
  controls for public and expensive endpoints.
- Define consent, export, correction, deletion, retention, backup, and incident
  response workflows for each data type.
- Review encryption, key management, database privileges, audit retention, and
  access monitoring for the deployment environment and target markets.
- Do not claim regulatory compliance until an appropriate independent review
  supports that claim.

### 4. Prepare reliable operations

- Add structured, privacy-safe application logs, error reporting, service
  metrics, alerts, and dependency health monitoring.
- Prove database backup restoration, migration rollback/recovery, and incident
  runbooks in a staging environment.
- Define deployment gates, staged rollout, secret rotation, and recovery targets.
- Load-test the API and verify database indexes, timeouts, and resource limits.

### 5. Complete high-value user workflows

- Add secure medical-document uploads with private object storage, short-lived
  download links, file validation, and retention controls.
- Replace chat polling with authenticated realtime delivery when operationally
  justified; preserve reliable history and reconnect behavior.
- Improve doctor discovery with specialty filters and clear provider profiles;
  keep patients in control of every connection and appointment decision.
- Improve onboarding, accessibility, localization, and user-facing privacy
  explanations.

### 6. Build responsible AI/ML capability

- Evaluate the doctor-name retrieval baseline using a curated, privacy-safe set
  of searches and known relevant provider names.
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
