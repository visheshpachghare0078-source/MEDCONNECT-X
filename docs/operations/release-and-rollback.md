# Pilot release gates and rollback plan

**Status:** Draft. The connected Supabase project is designated staging, but no
hosted release, owner approval, recovery rehearsal, or rollback has been
verified. Do not use real patient data or promote to production until the gates
below have evidence and approval.

## Release gates

Record an owner and evidence for each gate before promotion:

1. **Scope and review:** identify the change, affected data, reviewer,
   limitations, and support/on-call owner.
2. **Source and dependencies:** review the diff, dependency changes, API
   contract, migration plan, and secret/configuration changes.
3. **CI:** require backend, migration, administrator, Flutter, and API-contract
   checks to pass on the release commit. Record the actual CI run; do not rely
   on a draft checklist.
4. **Security and privacy:** verify authorization, logging, retention, database
   roles, external providers, and staging storage/scanner configuration.
5. **Recovery:** confirm a recent backup and successful isolated staging restore.
   Record the approved RPO/RTO and evidence link.
6. **Staging:** deploy the exact intended image/configuration with synthetic
   data. Verify schema revision, readiness, core workflows, alert delivery, and
   rollback path.
7. **Approval:** record approver, release window, cohort, observation period,
   stop conditions, and incident contact.

## Staged rollout

The service owner and product/operations reviewers must choose cohort sizes,
observation periods, and stop thresholds. Stop promotion for unexpected data
access, repeated readiness failures, scanner/backup alerts, material delivery
failures, elevated authorization errors, or an unresolved high-severity
incident.

## Rollback

1. The release or incident lead records the release identifier, time, and
   observed impact without copying patient data into incident channels.
2. Stop promotion and return traffic to the last compatible application image
   and configuration. Verify readiness, access control, and core workflows.
3. Do not automatically downgrade the schema. Prefer a reviewed,
   backward-compatible migration; for incompatible data changes use the
   approved recovery runbook or a reviewed forward fix.
4. Rotate exposed credentials through the approved secret manager/provider
   process. Confirm all replicas use consistent key versions before resuming.
5. Preserve restricted evidence, notify the incident owner, and document
   recovery, user impact, and follow-up actions.

## Release record

| Release | Commit / image digest | Gates and evidence | Approver | Cohort / window | Result / rollback |
| --- | --- | --- | --- | --- | --- |
| `staging-v0.1.0` | `d857d0d` | Deployed on Render (`https://medconnect-x-staging-api.onrender.com`). Live health check (`/api/v1/health`) returned `status: ok`; readiness check (`/api/v1/ready`) returned `database_connected: true`, `environment: staging`. Connected to Supabase staging project `MEDCONNECT-X` (`ap-northeast-1`) at Alembic revision `0013_audit_trigger_search_path`. | Verified by staging team; production approval pending | Staging / synthetic test data only | Deployed and verified |

## Targets and ownership requiring approval

| Decision | Owner | Approved value / evidence |
| --- | --- | --- |
| Recovery point objective (RPO) | Service owner | Pending |
| Recovery time objective (RTO) | Service owner | Pending |
| Release approver and incident lead | Service owner | Pending |
| Rollout cohort and observation period | Product and operations | Pending |
| Secret rotation cadence and emergency authority | Security owner | Pending |
