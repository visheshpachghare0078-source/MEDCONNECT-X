# MEDCONNECT X project progress

**Snapshot:** 2026-10-20  
**Target:** Complete at least 75% of the secure startup pilot scope.

## How the score works

This fixed 32-outcome checklist combines the working product baseline with the
roadmap's security, maintainability, operations, workflow, and AI/ML goals. Each
outcome is equally weighted for planning, not by engineering effort:

- **Complete:** 1 point, implemented or documented in the repository.
- **In progress:** 0.5 point, a usable baseline exists but a material part is
  missing or awaits review.
- **Not started:** 0 points.

The 75% target is 24 of 32 points. This score tracks delivery scope; it is not a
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
| 6 | Patient-doctor text chat | In progress | Message workflow exists; delivery uses polling instead of realtime. |
| 7 | Medical records | In progress | Text summaries exist; secure document upload and lifecycle controls are missing. |
| 8 | Prescription records | In progress | Medication records exist; pharmacy/e-prescribing integration is out of scope. |
| 9 | Generic push notifications | Complete | Firebase events omit message and medication details. |
| 10 | Appointment-scoped video calls | In progress | Daily integration exists; production account/configuration review remains. |
| 11 | Privacy-minimized audit trail and admin viewer | In progress | Backend events and viewer exist in the working tree; validation and deployment review remain. |
| 12 | Health checks, schema migrations, and CI foundation | In progress | Readiness, Alembic, and CI files exist; this snapshot has not been run. |
| 13 | Automated coverage across backend, mobile, admin, migrations, and contracts | In progress | Backend tests exist; several modules and contracts lack broad coverage. |
| 14 | Separate local/staging/production configuration and deploy/rollback guide | In progress | Local setup is documented; staging/production deployment and rollback evidence are missing. |
| 15 | Modular Flutter feature architecture | Not started | Most app code remains concentrated in `mobile/lib/main.dart`. |
| 16 | Consistent accessible, localized mobile/web experience | In progress | Usable screens exist; accessibility, localization, and consistent shared states need work. |
| 17 | Stable pagination and request cancellation | In progress | Audit history has cursor paging; growing product lists need a consistent approach. |
| 18 | Versioned API with checked/generated client contracts | In progress | `/api/v1` exists; client contract generation/checking is absent. |
| 19 | Threat model | In progress | Repository-based model exists; hosting and operator assumptions need review. |
| 20 | Server-side session revocation | In progress | Revocation implementation and migration are in the working tree; validation/deployment remain. |
| 21 | Account recovery, rate limits, abuse controls, and admin MFA | In progress | Shared limits now cover authentication, directory queries, chat sends, device registration, video creation, and audit-feed reads; recovery, admin MFA, ingress controls, and abuse monitoring remain. |
| 22 | Consent, export, correction, deletion, retention, and incident workflows | In progress | A data inventory and decision draft exists; approval and user/operator workflows still need implementation. |
| 23 | Deployment review of encryption, keys, database privileges, and audit retention | Not started | Hosting controls have not been verified. |
| 24 | Structured privacy-safe logs, error reporting, metrics, alerts, and dependency monitoring | In progress | Minimal structured request logs and `X-Request-ID` correlation exist; error reporting, metrics, alerts, and dependency monitoring remain. |
| 25 | Staging backup restore, migration recovery, and incident runbooks | Not started | Recovery has not been exercised or evidenced. |
| 26 | Deployment gates, staged rollout, secret rotation, and recovery targets | Not started | Release operations need definition and staging evidence. |
| 27 | API load/performance and resource-limit validation | Not started | No load evaluation is documented. |
| 28 | Secure medical-document upload workflow | Not started | Private storage, validation, short-lived links, and retention are absent. |
| 29 | Authenticated realtime chat | Not started | Current chat uses polling. |
| 30 | Improved provider profiles, onboarding, privacy explanations, and user experience | In progress | Core discovery exists; broader onboarding and experience improvements remain. |
| 31 | ML relevance evaluation, versioning, reproducibility, monitoring, and rollback | In progress | Ranker and governance guidance exist; evaluation and lifecycle controls are missing. |
| 32 | Keep clinical inference out of the current ML scope | Complete | Current ranker handles provider names; governance docs prohibit unapproved clinical decisions. |

## Current calculation

- Complete: **7** outcomes = 7 points.
- In progress: **18** outcomes = 9 points.
- Not started: **7** outcomes = 0 points.
- Total: **16 / 32 = 50%**.
- 75% target: **24 / 32 points**, so **8 points remain**.

The next work should prioritize authorization/security controls and deployment
evidence, then improve maintainability and user workflows. Recalculate this table
when an outcome is materially completed, and keep unverified work marked in
progress.
