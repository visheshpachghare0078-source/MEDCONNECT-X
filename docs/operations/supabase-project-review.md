# Connected Supabase project review

**Inspection date:** 2026-10-21  
**Method:** read-only Supabase project metadata, table listing, SQL catalog
queries, and security/performance advisors. No rows or secrets were read, and
no remote changes were made.

## Observed project

- Project name: `MEDCONNECT-X`; region: `ap-northeast-1`.
- Supabase reported the project as `ACTIVE_HEALTHY`, with PostgreSQL 17.11.
- The project’s intended environment is not labeled. Treat it as an
  unclassified development project until its owner confirms staging or
  production.
- The 15 application tables were empty at inspection and had row-level security
  enabled.
- No RLS policies or table grants for `anon`, `authenticated`, or
  `service_role` were found on those application tables. This blocks direct
  Data API access. The current application’s authorization is implemented in
  the FastAPI service, so do not add Supabase Auth policies without designing
  and reviewing that separate access path.
- The application tables are owned by `postgres`. That role has
  `BYPASSRLS`; the API’s actual database connection identity has not been
  verified. Before real data is used, confirm the API does not connect with a
  broadly privileged owner credential. Use distinct migration and server-only
  runtime credentials with only the privileges required by the API.
- Supabase’s migration registry was empty, while the application tables were
  present. The repository uses Alembic migrations. Reconcile this history and
  compare the live schema to Alembic head before applying migrations to this
  project.
- The `ensure_rls` event trigger is registered to run `public.rls_auto_enable()`
  after table-creating DDL. Supabase’s security advisor reports that this
  `SECURITY DEFINER` event-trigger function is executable by public roles.
  Verify its REST/API exposure and intended grants with the database owner;
  retain the trigger behavior that enables RLS unless a reviewed replacement
  is installed.
- Supabase’s security advisor reported 15 informational findings because RLS
  is enabled without policies. This matches the current deny-by-default direct
  Data API setup, but must be revisited if browser/mobile clients ever access
  these tables directly.
- The performance advisor identified missing indexes for the reviewer/closer
  foreign keys on `care_connections`, `doctor_verifications`, and
  `privacy_requests`. Alembic revision `0011_reviewer_foreign_key_indexes`
  adds those indexes locally. The hosted database has not been migrated; verify
  the current schema and apply the reviewed Alembic revision through the
  designated deployment process.
- The advisor also reported unused indexes. With all application tables empty,
  there is no workload evidence to justify removing them.

## Required owner actions

1. Identify whether this project is staging or production and name its owner.
2. Verify TLS, network restrictions, encryption, backup/restore settings,
   retention, storage bucket permissions, and service credentials in the
   Supabase dashboard.
3. Identify the database role used by the deployed API and separate runtime
   access from schema migration privileges. Never put a database owner or
   service-role credential in a mobile or browser client.
4. Reconcile the empty Supabase migration registry with the repository’s
   Alembic history before applying revision `0011`.
5. Review the event-trigger function warning and capture the result. Do not
   disable automatic RLS enforcement without a tested replacement.
6. Record reviewer, date, evidence links, findings, and resolution in the
   access-controlled release record. Keep patient data disabled until approval.
