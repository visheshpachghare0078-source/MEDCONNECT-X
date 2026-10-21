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

Supabase records the one-time reconciliation as a Supabase migration; Alembic
tracks application schema changes from the `0012_privacy_fulfillment` baseline
onward. The follow-up `20261021_harden_audit_trigger_search_path.sql` applies
revision `0013_audit_trigger_search_path` to staging. Future application schema
changes must continue to use new Alembic revisions and the documented release
process.
