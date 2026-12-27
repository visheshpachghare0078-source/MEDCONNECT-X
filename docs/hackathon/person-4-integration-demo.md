# Person 4 — Admin, integration, and demo reliability

## Mission

Own cross-app integration, a truthful view of runtime AI/ML status, test/demo
setup, and the final presentation. Keep the React admin portal optional in the
live story unless a local admin account is already provisioned.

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
4. Run the end-to-end demo and record blockers:
   patient uses Care Navigator → patient submits Smart Intake → patient saves
   the record → doctor reviews it after connection acceptance → appointment or
   follow-up is visible.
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
