# Database migrations

The backend uses Alembic. Migration configuration lives in `backend/alembic.ini`
and revision scripts live in `backend/migrations/versions/`.

Run migrations from `backend/`:

```sh
alembic upgrade head
```

The first revision, `0001_initial_schema`, creates the current core SQLAlchemy
schema for a new database; `0002_audit_events` adds privacy-minimized access
metadata. Before applying migrations to an existing database, take a backup.
If the existing schema was created by the earlier development `create_all`
flow, compare it with the revision and then use `alembic stamp 0001_initial_schema`
to record the baseline without rebuilding tables, then run `alembic upgrade head`
to apply later revisions. Do not stamp a database with unreviewed schema
differences. Add a new revision for every later schema change; do not edit a
revision after it has been applied outside a disposable database.

## Existing MEDCONNECT-X staging database

The connected staging project was created before Alembic tracked its schema.
The reviewed one-time reconciliation is in
`20261021_reconcile_medconnect_staging_to_alembic_0012.sql`. It checks that all
expected application tables exist and are empty, adds the missing columns and
indexes through idempotent DDL, installs the append-only audit-event triggers,
limits direct access to the RLS auto-enable helper, enables RLS on the Alembic
version table through the existing event trigger, and records
`0012_privacy_fulfillment` as the initial Alembic baseline. The script aborts if the
database does not match the expected empty staging state. Apply it only to the
confirmed staging project through the Supabase migration workflow, then verify
the resulting schema and version before running future Alembic migrations.

Supabase records the one-time reconciliation and audit-trigger hardening as
Supabase migrations; Alembic separately tracks application schema revisions.
The connected staging database reports Alembic revision
`0017_user_experience`. Its `appointments.reschedule_requested_by_user_id`
column and `fk_appointments_reschedule_requester` constraint were repaired
manually after the revision had been recorded. The idempotent Alembic revision
`0018_reconcile_reschedule_requester` captures that repair in reviewable source
form. It has not been applied to any database. Its downgrade intentionally
retains the column and foreign key to avoid deleting valid reschedule state.

Before a release, review the migration and inspect the target Alembic version
and schema. Do not replay old SQL reconciliation migrations or stamp a database
without reviewing its actual schema first. Supabase's migration ledger is not a
substitute for checking the `alembic_version` table.
