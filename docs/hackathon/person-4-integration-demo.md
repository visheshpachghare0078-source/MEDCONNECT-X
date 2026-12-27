# Person 4 — Admin, integration, and demo reliability

## Mission

Own cross-app integration, a truthful view of runtime AI/ML status, test/demo
setup, and the final presentation. Keep the React admin portal optional in the
live story unless a local admin account is already provisioned.

## Recommended hackathon story

**One-line pitch:** MEDCONNECT-X gives patients and verified clinicians one
consent-aware place to coordinate appointments and carry care context forward.
It is a prototype, not a clinical decision system.

Use one continuous, two-minute patient-to-doctor story:

1. **0:00–0:20 — The problem:** fragmented records and follow-up make it hard
   for patients and clinicians to keep context together.
2. **0:20–0:50 — Patient:** show a verified doctor profile and request an
   appointment using a synthetic account.
3. **0:50–1:25 — Doctor:** switch to the prepared clinician account, confirm
   the request, and review a patient-shared synthetic record through the
   authorized connection.
4. **1:25–1:45 — Continuity:** show the patient the appointment and a
   clinician-reviewed visit summary, if this path has passed the full rehearsal.
5. **1:45–2:00 — Trust and limits:** state that the demo uses synthetic data;
   the Care Navigator is for app-help questions, not clinical advice.

Pre-seed the accepted synthetic connection and record so setup does not consume
the demo. Only show actions that have passed a clean-start rehearsal. If visit
summaries or an external integration are not reliable, omit that step rather
than imply it succeeded; keep a short backup recording for staging failures.
Do not add a separate feature tour.

Before making impact claims, ask a few intended users to complete the same
patient-to-doctor task. Record the number of participants, task completion,
time, and observed blockers. Report the sample size and results as exploratory;
if no user test was completed, say impact has not yet been measured. Do not
present synthetic model evaluation as clinical accuracy or user-impact
evidence.

## Existing code to start from

- `admin/src/features/analytics/AIAnalyticsPanel.tsx` — aggregate telemetry
  and runtime feature-flag status; it is not model-accuracy reporting.
- `admin/src/main.tsx` and `admin/src/services/api.ts` — admin app and backend
  client.
- `admin/src/main.test.tsx` and `admin/src/services/api.test.ts` — existing
  admin tests.
- `backend/app/core/config.py` and `backend/.env.example` — local feature
  configuration.
- `docs/ai-ml/model-governance.md` — AI/ML boundaries and deployment controls.

## Deliverables

1. In the first 15 minutes, agree on the demo narrative and shared API/settings
   with all teammates. Confirm individual file ownership.
2. Make the whole stack runnable for the team. Verify local settings for
   `CARE_NAVIGATOR_ENABLED` and `CARE_NAVIGATOR_INTENT_MODEL_ENABLED`; the
   guide fallback should work without an external LLM key. Never change
   production settings or commit secrets.
3. Prepare synthetic patient/doctor accounts with an accepted connection and
   one patient-owned Smart Intake record. The doctor must access it only
   through the existing authorization flow.
4. Rehearse the patient-to-doctor story above and record blockers. Keep the
   Care Navigator optional; show it only if its app-help fallback is reliable.
5. Verify admin build/tests and AI telemetry only if time and a provisioned
   admin account permit. Do not spend the core demo window configuring MFA.
6. Prepare one clear and one uncertain app-help prompt, an error/fallback
   scenario, a two-minute pitch, and a backup recording/screenshots.

## 8-hour timebox

- **0:00–0:15:** lock feature scope, flags, demo story, and code ownership.
- **0:15–1:00:** start API, mobile, and—if practical—admin; check feature flags.
- **1:00–2:00:** perform the first patient-to-doctor smoke test and expose
  blockers.
- **2:00–4:00:** integrate each owner's changes; sync at hours 2 and 4.
- **4:00–6:00:** repeat the full flow, fix only blockers, verify safe fallback.
- **6:00–7:00:** freeze features; run targeted backend/mobile/admin checks.
- **7:00–8:00:** rehearse from a clean launch and prepare the backup demo.

## Coordination rules

- Person 1 owns backend AI/ML and API behavior.
- Person 2 owns patient-facing Flutter screens.
- Person 3 owns doctor-facing Flutter screens and authorized record review.
- Person 4 owns integration, admin-only work, test/demo setup, and rehearsal.
- Share contract or feature-flag changes before relying on them in another
  person's work.
- Use synthetic data only. Do not add real patient information to demo logs,
  screenshots, or recordings.

## Acceptance checklist

- The core demo runs from a clean start without relying on an external LLM
  provider.
- The model is described as app-help intent classification on synthetic
  examples, not clinical AI.
- The doctor receives no record access until the existing connection
  authorization permits it.
- If an optional feature or admin account is unavailable, the demo still
  completes without a success-shaped fallback.
- All team members know the demo sequence and their handoff points.
