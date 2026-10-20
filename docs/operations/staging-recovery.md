# Staging backup and migration recovery runbook

**Status:** procedure exercised against a disposable local PostgreSQL 16
environment with synthetic data. Repeat against the actual staging provider
before a pilot; this local rehearsal does not verify hosted backup permissions,
encryption, or recovery targets. Do not experiment on production.

## Before an exercise

1. Name an exercise lead, database operator, application operator, and reviewer.
2. Record the staging project, current image digest, database migration head,
   backup identifier, backup age, expected recovery point, and target recovery
   time. The service owner must approve recovery targets before a pilot; this
   document does not set them.
3. Confirm the destination is isolated, access-controlled, and contains no real
   patient data. Restrict outbound notifications and integrations so the
   restored app cannot contact real users or providers.
4. Confirm that the backup is readable and that its key material is available
   through the approved secret manager. Do not paste credentials into this log.

## Restore and recover

1. Announce the exercise and capture the current staging image/database state.
2. Restore the chosen backup into an isolated database using the hosting
   provider's documented restore process. Keep the source backup unchanged.
3. Deploy the matching application image first. Check `/api/v1/health` and
   `/api/v1/ready`; inspect the deployed Alembic revision with `alembic current`
   and compare it with the intended image's migration head.
4. If a reviewed forward migration is required, take a fresh backup and apply
   `alembic upgrade head` using the deployment migration identity. Do not run an
   unreviewed `alembic downgrade` against recovered data.
5. With approved synthetic fixtures, verify login, role boundaries, a sample
   appointment, medical-record access, private-document access where storage
   is configured, audit visibility, notifications disabled for real users, and
   key external-service failure paths.
6. Confirm the restored environment's access controls, retention, and backup
   lifecycle. In particular, verify whether objects deleted before the backup
   were reintroduced by database or storage restoration.
7. Record elapsed recovery time, data point restored, failed checks, evidence
   locations, corrective actions, owners, and due dates. Do not call the
   exercise successful while a high-risk check remains unexplained.

## Failure and rollback

- Stop the exercise if the restore target is not isolated, keys are unavailable,
  unexpected real data appears, or any step risks modifying production.
- Preserve diagnostic evidence with approved access controls. Record identifiers
  and timestamps, not patient content or secrets.
- For an application release failure, return to the previous image only when its
  schema remains compatible. If a migration has changed persisted data, use the
  reviewed forward-repair or provider restore procedure; do not assume an image
  rollback reverses a database migration.
- After recovery, rotate any credential exposed during the exercise and verify
  access revocation.

## Exercise record

| Date | Environment | Backup / image | Result | Recovery time / point | Evidence | Owner / follow-up |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-10-21 | Disposable local PostgreSQL 16; loopback API environment | Fresh `pg_dump -Fc` of schema at Alembic `0009_profile_public_bio` | Passed: downgraded to `0008`, upgraded to head, restored the dump to a second database, and confirmed the migration revision plus synthetic profile data and default `bio_public=false` | Local synthetic row and schema recovered; no RTO/RPO target measured | This record; temporary database and dump removed after verification | Hosted staging rehearsal, named operator, and approved RTO/RPO still required |
