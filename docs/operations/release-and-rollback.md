# Pilot release gates and rollback plan

**Status:** release procedure draft. Deployment approval, cohort size, recovery
targets, and secret-rotation cadence must be assigned and approved by the
service owner. No staging release or rollback has been demonstrated here.

## Release gates

Do not promote a release until each gate has an owner and recorded evidence:

1. **Scope and review:** identify the change, affected data, user groups,
   reviewer, known limitations, and support/on-call owner.
2. **Source and dependencies:** review the code diff and dependency changes;
   resolve the OpenAPI snapshot check; review migrations and secret/config
   changes.
3. **CI:** require backend tests, migration upgrade checks, administrator build,
   Flutter checks, and API contract checks to pass on the release commit.
4. **Security and privacy:** close high-risk authorization findings; review
   logging, retention, data flow, role access, and external-provider settings.
   For medical documents, verify the private bucket, ClamAV reachability and
   signature freshness, retention value, scheduled purge, and ingress caps.
5. **Recovery:** confirm a recent backup and a successful staging restore on a
   compatible release. Link the recovery record and approved RPO/RTO.
6. **Staging:** deploy the exact image digest and configuration intended for the
   pilot; check readiness, migration state, core user flows, alert delivery, and
   rollback path using synthetic data.
7. **Approval:** record the named approver, release window, user communication,
   rollout cohort and duration, stop conditions, and incident contact.

## Staged rollout

Promote from staging to an internal/pilot cohort, then expand only after the
approved observation period and acceptance criteria are met. The service owner
must set cohort sizes, observation duration, and stop thresholds before launch;
this repository does not choose them. Stop promotion on elevated authorization
errors, unexpected data access, repeated readiness failures, scanner/backup
alerts, material delivery failures, or an unresolved high-severity incident.

## Rollback

1. The incident or release lead declares a rollback and records the time,
   release digest, and observed impact without copying patient data into the
   incident channel.
2. Stop further rollout. Return traffic to the last known compatible image and
   configuration; verify `/api/v1/ready`, access control, and core workflows.
3. Do not automatically downgrade the schema. Use a backward-compatible
   migration strategy where possible. For incompatible data changes, follow the
   approved recovery runbook or ship a reviewed forward fix.
4. Revoke or rotate exposed credentials through the secret manager and provider
   consoles. JWT key rotation invalidates existing tokens; MFA key rotation
   requires administrator re-provisioning. Confirm all replicas use consistent
   key versions before resuming traffic.
5. Review audit, ingress, provider, and application signals; preserve evidence
   with restricted access; notify the incident owner; and document recovery,
   user impact, and corrective actions.

## Release record

| Release | Commit / image digest | Gates and evidence | Approver | Cohort / window | Result / rollback |
| --- | --- | --- | --- | --- | --- |
| Pending | Pending | No release recorded | Pending | Pending | Not demonstrated |

## Targets and ownership requiring approval

| Decision | Owner | Approved value / evidence |
| --- | --- | --- |
| Recovery point objective (RPO) | Service owner | Pending |
| Recovery time objective (RTO) | Service owner | Pending |
| Release approver and incident lead | Service owner | Pending |
| Rollout cohort and observation period | Product and operations | Pending |
| Secret rotation cadence and emergency authority | Security owner | Pending |
