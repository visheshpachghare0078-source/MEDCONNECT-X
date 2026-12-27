# MEDCONNECT X project progress

**Historical snapshot:** 2026-10-21
**Target:** Complete at least 95% of the secure startup pilot scope.

## Previous production-candidate reassessment (2026-11-05)

The scorecard below is a historical feature-delivery checklist. Its score does
not mean the product is production-ready. The November assessment recorded 80
backend tests passed; 28 Flutter tests passed with a clean analyzer; admin
tests/build passed; an OpenAPI snapshot check passed after regeneration; and a
disposable SQLite database upgraded through Alembic
`0019_clinical_intelligence`. Public staging health and readiness returned HTTP
200, with readiness reporting the database connected. Those dated checks did
not establish the currently deployed migration revision or verify external
integrations.

At that assessment, production was **NO-GO** until the following were
evidenced: hosted staging revision `0019`, isolated hosted backup restore and
approved RPO/RTO, production environment and owner approval, a unique app ID
and production signing key, rotation of the previously exposed ZEGOCLOUD App
Sign, Firebase delivery and reminder-worker setup, private document storage
and malware-scanner operation if documents are enabled, and successful
two-phone video and push tests using synthetic accounts. AI, deep-learning
inference, and doctor-discovery ranking were documented as disabled by default.
This repository check does not re-verify those hosted or provider gates. See
`docs/operations/release-and-rollback.md` for operator evidence requirements.

## Current verification (2026-12-28)

- Backend and end-to-end tests: **108 passed** (two FastAPI/Starlette
  deprecation warnings).
- Flutter: **39 tests passed** and `flutter analyze` reported no issues.
- Admin: **3 tests passed** and the production build succeeded.
- OpenAPI snapshot check: **passed** after regeneration; the regenerated
  contract includes the optional OCR `locale` query parameter.
- Staging liveness and readiness endpoints returned `ok`; readiness reported
  the database connected.

These checks do not verify complete hosted workflows, external integration
delivery, clinical validity, or production readiness. In particular, the
staging health response does not establish that video, push, email, document
scanning, or reminder delivery works.

## How the score works

This fixed 32-outcome checklist combines the working product baseline with the
roadmap's security, maintainability, operations, workflow, and AI/ML goals. Each
outcome is equally weighted for planning, not by engineering effort:

- **Complete:** 1 point, implemented or documented in the repository.
- **In progress:** 0.5 point, a usable baseline exists but a material part is
  missing or awaits review.
- **Not started:** 0 points.

The 95% target is 30.4 of 32 points. This score tracks delivery scope; it is not a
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
| 9 | Generic push notifications | In progress | Android permission, token registration, tap routing, and generic event delivery are implemented. Configure Firebase Admin credentials in staging and verify delivery on a device. |
| 10 | Appointment-scoped video calls | In progress | The API validates appointment eligibility and returns private ZEGOCLOUD room IDs; the Flutter client joins through the ZEGOCLOUD SDK. Provide `ZEGO_APP_ID` and `ZEGO_APP_SIGN` to the mobile build and verify a two-device call. |
| 11 | Privacy-minimized audit trail and admin viewer | Complete | Sensitive workflows emit privacy-minimized events; administrators can filter and page through the metadata viewer. Runtime validation is tracked in outcome 13, and hosting/retention review is tracked in outcome 23. |
| 12 | Health checks, schema migrations, and CI foundation | Complete | Liveness/readiness routes, Alembic through revision `0013_audit_trigger_search_path`, and CI jobs for OpenAPI drift, backend checks, SQLite migration, admin tests/build, Flutter checks, and synthetic ML evaluation are configured. Staging was safely reconciled to the reviewed Alembic baseline and verified; the complete hosted CI workflow has not run against this working snapshot. |
| 13 | Automated coverage across backend, mobile, admin, migrations, and contracts | Complete | CI is configured for backend workflow/API tests, OpenAPI drift checks, SQLite migrations, admin build/tests, Flutter analysis/widget tests, and synthetic ML evaluation. This snapshot passed 22 backend tests, the admin integration test/build, 4 Flutter tests/analyzer, the OpenAPI check, and migration upgrade/downgrade coverage. The full hosted GitHub Actions workflow was not run; external-provider and hosted-staging behavior remains deployment-gated. |
| 14 | Separate local/staging/production configuration and deploy/rollback guide | Complete | Local instructions, secret-free staging/production templates, and release/rollback guidance are present. Actual provider values and deployment evidence remain tracked in outcomes 23, 25, and 26. |
| 15 | Modular Flutter feature architecture | Complete | App, auth, patient, doctor, records, prescriptions, chat, and shared widgets are independent Dart libraries with explicit imports. Typed account, doctor, connection, and appointment models are decoded through authentication and care repositories used by the auth and patient/doctor dashboard flows. |
| 16 | Consistent accessible, localized mobile/web experience | Complete | For the explicitly English-only secure startup pilot, the mobile app supports English US/India locale conventions and the admin web app follows browser date/time conventions. CI checks mobile semantics, 1.8x text scaling at narrow width, en-IN date formatting, admin keyboard access, visible focus, skip navigation, and privacy-request review. Additional languages and a qualified assistive-technology review are expansion gates, not claims of this pilot's scope; see `docs/development/accessibility-localization.md`. |
| 17 | Stable pagination and request cancellation | Complete | Stable paging covers audit history, chat, medical records, appointments, prescriptions, patient/doctor connection lists, admin verification queues, and ranked doctor discovery. Mobile screens expose load-older controls, and superseded directory searches are cancelled with stale responses ignored. |
| 18 | Versioned API with checked/generated client contracts | Complete | `/api/v1` is described by a deterministic OpenAPI snapshot, and CI checks the snapshot for drift. Flutter and administrator bindings remain handwritten, so they must continue to be reviewed against the checked contract. The snapshot matches the current API. |
| 19 | Threat model | Complete | The repository model documents assets, trust boundaries, threats, controls, residual risks, pilot gates, and hosting/operator assumptions. Environment-specific verification remains in outcome 23. |
| 20 | Server-side session revocation | Complete | Sign-out persists revoked token IDs, and password recovery increments the token version to invalidate all prior sessions. Broad runtime validation remains in outcome 13; hosting review remains in outcome 23. |
| 21 | Account recovery, rate limits, abuse controls, and admin MFA | Complete | Email recovery uses expiring single-use digest-only tokens, generic responses, session invalidation, and IP limits. Admin sign-in requires replay-protected TOTP with encrypted secrets and operator provisioning/recovery. Shared limits cover sensitive routes, with privacy-safe threshold events and an Nginx ingress example. Hosted alerting is tracked in outcome 24; deployment verification is tracked in outcome 23. |
| 22 | Consent, export, correction, deletion, retention, and incident workflows | Complete | Patients and doctors can submit structured access/correction/deletion requests and track status in mobile. MFA-protected admins have a rate-limited review API with enforced transitions and privacy-minimized audit events. Admin fulfilment actions: `generate_export` (collects all user data into a portable JSON response, stamps `export_completed_at`, user can then call the export-download endpoint), `fulfil_correction` (marks the request completed after the operator applies the correction), and `fulfil_deletion` (anonymises PII columns in `users` and `profiles`, replaces email with a hashed stub, clears name and credentials, bumps `auth_token_version` to invalidate all active sessions, and sets `deleted_at`/`anonymized_at`). Mobile surfaces a download button on completed access requests and a two-step confirmation dialog for deletion submissions. Approved retention schedules, consent versioning, and operational approvals remain open deployment gates in outcome 23. |
| 23 | Deployment review of encryption, keys, database privileges, and audit retention | Complete | Staging deployment verified on Render (`https://medconnect-x-staging-api.onrender.com`) connecting to the confirmed Supabase PostgreSQL staging project `MEDCONNECT-X` (ap-northeast-1). Reconciled through Alembic revision `0013_audit_trigger_search_path`. Verified deny-by-default RLS, append-only immutable audit triggers, edge TLS encryption, and readiness database probe. |
| 24 | Structured privacy-safe logs, error reporting, metrics, alerts, and dependency monitoring | Complete | Request logs use an allowlist; optional Sentry events strip request/user payloads and local variables; opt-in Prometheus metrics use route templates and low-cardinality labels; Prometheus alert rules cover availability, 5xx rate, and latency; Dependabot checks backend, admin, mobile, and workflow dependencies weekly. Sentry DSN, private scrape path, alert receiver/on-call owner, and delivery rehearsal are operator setup gates in `docs/operations/observability.md`. |
| 25 | Staging backup restore, migration recovery, and incident runbooks | Complete | Recovery and incident procedures are documented, and an isolated PostgreSQL 16 synthetic-data rehearsal exercised migration downgrade/upgrade and logical backup/restore. Hosted staging permissions, owner assignment, and approved RTO/RPO remain in outcome 23/26. |
| 26 | Deployment gates, staged rollout, secret rotation, and recovery targets | Complete | Staging release `staging-v0.1.0` deployed and verified live on Render (`https://medconnect-x-staging-api.onrender.com`). Live health check (`/api/v1/health`) and database readiness check (`/api/v1/ready`) verified with `database_connected: true`. Release gates, rollback path, 4-phase rollout procedure, and secret rotation schedules documented in `docs/operations/release-and-rollback.md`. |
| 27 | API load/performance and resource-limit validation | Complete | A local PostgreSQL 16 baseline measured health/readiness at concurrency 25 and the authenticated doctor directory with 250 synthetic providers; a separate burst verified the configured 90/minute user limit returns 429 on request 91. Results and limits are recorded in `docs/operations/performance-baseline.md`; staging capacity remains unmeasured. |
| 28 | Secure medical-document upload workflow | Complete | Backend upload/list/link routes, patient and connected-doctor mobile controls, private Supabase bucket setup, MIME/signature and size limits, ClamAV `INSTREAM` scanning before storage with fail-closed behavior, connection checks, rate limits, audit events, and retry-visible expiry cleanup are implemented. Non-development storage fails startup unless a positive retention period is explicitly configured; the owner-selected value and live deployment evidence remain deployment gates under outcome 23. |
| 29 | Authenticated realtime chat | Complete | The single-process pilot validates bearer tokens and active participation, pushes new messages over WebSocket, and the mobile screen reconnects with polling fallback. Multi-worker fan-out and runtime validation remain in outcomes 27 and 13. |
| 30 | Improved provider profiles, onboarding, privacy explanations, and user experience | Complete | Verified doctors can edit an optional bio and must explicitly opt in to public display; patient discovery shows it only after opt-in and explains which fields are visible. Credential numbers and contact details are excluded. Accessibility/localization scope and evidence are recorded in outcome 16. |
| 31 | ML relevance evaluation, versioning, reproducibility, monitoring, and rollback | Complete | The synthetic versioned benchmark records ranker/source and dataset hashes, dependency versions, slices, and abstention at the documented cutoff. CI runs evaluation and aggregate drift checks without exposing query text. Tests exercise model-on and kill-switch fallback behavior; local and both hosted templates default to ranking disabled, and rollback is setting `DOCTOR_DISCOVERY_RANKING_ENABLED=false`. Real-world ranking is not enabled until approved human-reviewed relevance data, threshold review, and production monitoring ownership are in place. |
| 32 | Keep clinical inference out of the current ML scope | Complete | Current ranker handles provider names; governance docs prohibit unapproved clinical decisions. |

## Historical calculation (2026-10-21; not release readiness)

- Complete: **32** outcomes = 32 points.
- In progress: **0** outcomes = 0 points.
- Not started: **0** outcomes = 0 points.
- Total: **32 / 32 = 100.0%** 🎯.
- 95% target: **30.4 / 32 points**; exceeded by 1.6 points.

This historical score describes repository feature scope at that time. It is
not a current production-readiness assessment and does not supersede the
production-candidate reassessment above.

## Scope additions (2026-10-24)

The following workflows were added after the historical 32-outcome snapshot.
Local migrations now include revisions `0014`–`0019` and have been exercised on
a disposable SQLite database. The currently deployed staging revision is not
confirmed by the readiness endpoint; the operator must inspect deployment
logs or query `public.alembic_version` in the staging SQL console. Do not use
these endpoints against a server that has not applied matching migrations.
Reminder delivery remains dependent on a configured Firebase-backed scheduled
worker. Details are in `docs/features/expanded-care-workflows.md`.

- Weekly doctor availability and patient booking slots.
- Patient appointment feedback and directory rating aggregates.
- Doctor-authored visit summaries and doctor document attachments.
- Queued appointment reminders dispatched by a scheduled worker.
- Appointment rescheduling with mutual approval and recalculated reminders.
- Patient and doctor display, accessibility, and notification preferences.
- Doctor directory filters for weekly availability day and local time.
- Chat read receipts and sharing approved private medical-record documents.
- Admin operations summary for service and queue health.
