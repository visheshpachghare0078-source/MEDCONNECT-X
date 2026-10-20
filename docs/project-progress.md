# MEDCONNECT X project progress

**Snapshot:** 2026-10-21
**Target:** Complete at least 80% of the secure startup pilot scope.

## How the score works

This fixed 32-outcome checklist combines the working product baseline with the
roadmap's security, maintainability, operations, workflow, and AI/ML goals. Each
outcome is equally weighted for planning, not by engineering effort:

- **Complete:** 1 point, implemented or documented in the repository.
- **In progress:** 0.5 point, a usable baseline exists but a material part is
  missing or awaits review.
- **Not started:** 0 points.

The 80% target is 25.6 of 32 points. This score tracks delivery scope; it is not a
measure of elapsed effort, clinical safety, regulatory compliance, or production
readiness. External deployment controls and unrun checks do not count as proven.

## Scorecard

| # | Outcome | Status | Evidence or remaining work |
| --- | --- | --- | --- |
| 1 | Patient/doctor account registration, login, and profiles | Complete | Backend auth and profile workflows are present. |
| 2 | Doctor verification and administrator review | Complete | Submission, admin queue, and review workflows are present. |
| 3 | Verified doctor discovery | Complete | Directory supports name query and specialty filtering; name ranker is integrated. |
| 4 | Patient-doctor connection lifecycle | Complete | Requests, decisions, accepted connections, and revocation are implemented. |
| 5 | Appointment lifecycle | Complete | Request, confirm/decline, cancellation, and conflict checks are implemented. |
| 6 | Patient-doctor text chat | Complete | Patients and doctors can read and send messages within accepted connections; the mobile client uses WebSocket delivery with polling fallback. Realtime delivery maturity is tracked separately in outcome 29. |
| 7 | Medical records | Complete | Patients can create and view summaries, connected doctors can read them, and private document attachments are implemented. Correction/deletion workflows and retention decisions remain in outcome 22; deployment verification remains in outcome 23. |
| 8 | Prescription records | Complete | Doctors can record medication instructions for an accepted connection, and patients can read their history. Pharmacy/e-prescribing integration is out of scope. |
| 9 | Generic push notifications | Complete | Firebase events omit message and medication details. |
| 10 | Appointment-scoped video calls | Complete | The API scopes private Daily rooms and participant tokens to confirmed appointments and their join window, and mobile screens provide the join flow. Live provider configuration and deployment review remain in outcome 23. |
| 11 | Privacy-minimized audit trail and admin viewer | Complete | Sensitive workflows emit privacy-minimized events; administrators can filter and page through the metadata viewer. Runtime validation is tracked in outcome 13, and hosting/retention review is tracked in outcome 23. |
| 12 | Health checks, schema migrations, and CI foundation | Complete | Liveness/readiness routes, Alembic through migration `0009_profile_public_bio`, and CI jobs for OpenAPI drift, backend checks, SQLite migration, and the admin build are configured. Migration through `head` succeeded on a fresh SQLite database; the complete CI workflow has not run against this working snapshot. |
| 13 | Automated coverage across backend, mobile, admin, migrations, and contracts | In progress | Backend tests exist; several modules and contracts lack broad coverage. |
| 14 | Separate local/staging/production configuration and deploy/rollback guide | Complete | Local instructions, secret-free staging/production templates, and release/rollback guidance are present. Actual provider values and deployment evidence remain tracked in outcomes 23, 25, and 26. |
| 15 | Modular Flutter feature architecture | In progress | `main.dart` now contains startup wiring; authentication, patient, doctor, records, prescriptions, chat, and shared UI are split into feature/widget files. They still share one Dart library, and typed domain models and repositories remain. |
| 16 | Consistent accessible, localized mobile/web experience | In progress | Usable screens exist; accessibility, localization, and consistent shared states need work. |
| 17 | Stable pagination and request cancellation | In progress | Audit, chat, and medical-record history support stable cursor paging, with record paging integrated into patient and doctor mobile views. Doctor-directory searches now cancel superseded requests and ignore stale responses; other growing lists still need paging. |
| 18 | Versioned API with checked/generated client contracts | Complete | `/api/v1` is described by a deterministic OpenAPI snapshot, and CI checks the snapshot for drift. Flutter and administrator bindings remain handwritten, so they must continue to be reviewed against the checked contract. The snapshot matches the current API. |
| 19 | Threat model | Complete | The repository model documents assets, trust boundaries, threats, controls, residual risks, pilot gates, and hosting/operator assumptions. Environment-specific verification remains in outcome 23. |
| 20 | Server-side session revocation | Complete | Sign-out persists revoked token IDs, and password recovery increments the token version to invalidate all prior sessions. Broad runtime validation remains in outcome 13; hosting review remains in outcome 23. |
| 21 | Account recovery, rate limits, abuse controls, and admin MFA | Complete | Email recovery uses expiring single-use digest-only tokens, generic responses, session invalidation, and IP limits. Admin sign-in requires replay-protected TOTP with encrypted secrets and operator provisioning/recovery. Shared limits cover sensitive routes, with privacy-safe threshold events and an Nginx ingress example. Hosted alerting is tracked in outcome 24; deployment verification is tracked in outcome 23. |
| 22 | Consent, export, correction, deletion, retention, and incident workflows | In progress | A data inventory and decision draft exists; approval and user/operator workflows still need implementation. |
| 23 | Deployment review of encryption, keys, database privileges, and audit retention | In progress | A pilot hosting review checklist now identifies required evidence; actual provider settings, owners, and findings are unreviewed. |
| 24 | Structured privacy-safe logs, error reporting, metrics, alerts, and dependency monitoring | In progress | Minimal structured request logs and `X-Request-ID` correlation exist; error reporting, metrics, alerts, and dependency monitoring remain. |
| 25 | Staging backup restore, migration recovery, and incident runbooks | In progress | A staging recovery procedure and evidence record are documented; no restore or migration recovery exercise has been performed. |
| 26 | Deployment gates, staged rollout, secret rotation, and recovery targets | In progress | Release gates, staged rollout, rollback, and approval fields are documented; owner decisions and staging evidence remain. |
| 27 | API load/performance and resource-limit validation | In progress | A loopback-first k6 profile and evidence instructions are documented; no baseline has been run. |
| 28 | Secure medical-document upload workflow | In progress | Backend upload/list/link routes, patient and connected-doctor mobile controls, private Supabase bucket setup, MIME/signature and size limits, ClamAV `INSTREAM` scanning before storage with fail-closed behavior, connection checks, rate limits, audit events, and retry-visible expiry cleanup are implemented. Chosen retention policy and pilot deployment verification remain. |
| 29 | Authenticated realtime chat | Complete | The single-process pilot validates bearer tokens and active participation, pushes new messages over WebSocket, and the mobile screen reconnects with polling fallback. Multi-worker fan-out and runtime validation remain in outcomes 27 and 13. |
| 30 | Improved provider profiles, onboarding, privacy explanations, and user experience | Complete | Verified doctors can edit an optional bio and must explicitly opt in to public display; patient discovery shows it only after opt-in and explains which fields are visible. Credential numbers and contact details are excluded. Broader accessibility/localization remain in outcome 16. |
| 31 | ML relevance evaluation, versioning, reproducibility, monitoring, and rollback | In progress | A synthetic versioned benchmark records the ranker/source and dataset hashes, dependency versions, slices, and abstention at the documented 0.15 cutoff. Approved human-reviewed relevance data, monitoring, and rollback evidence remain. |
| 32 | Keep clinical inference out of the current ML scope | Complete | Current ranker handles provider names; governance docs prohibit unapproved clinical decisions. |

## Current calculation

- Complete: **20** outcomes = 20 points.
- In progress: **12** outcomes = 6 points.
- Not started: **0** outcomes = 0 points.
- Total: **26 / 32 = 81.25%**.
- 80% target: **25.6 / 32 points**; reached.

The next work should prioritize authorization/security controls and deployment
evidence, then improve maintainability and user workflows. Recalculate this table
when an outcome is materially completed, and keep unverified work marked in
progress.
