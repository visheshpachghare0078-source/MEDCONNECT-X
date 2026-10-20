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
