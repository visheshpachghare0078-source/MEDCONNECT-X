# Connected Supabase project review

**Inspection and change date:** 2026-10-21
**Method:** Supabase project metadata, SQL catalog queries, and
security/performance advisors. No application rows or secrets were read. Two
reviewed, additive migrations were applied to the confirmed staging project.

## Observed project and changes

- Project: `MEDCONNECT-X`, region `ap-northeast-1`; Supabase reported
  `ACTIVE_HEALTHY` with PostgreSQL 17.11.
- The user confirmed that this project is staging and that they own it. The
  database operator is still unidentified.
- All 15 application tables were empty before and after the changes, and all
  have row-level security enabled.
- Supabase originally reported no migrations and `public.alembic_version` was
  absent. The repository's Alembic head was `0012_privacy_fulfillment`. A direct
  `alembic upgrade head` would have tried to recreate existing tables, so a
  reviewed additive reconciliation was applied instead.
- Supabase migration `reconcile_medconnect_staging_to_alembic_0012` added the
  expected columns and indexes from revisions `0006`–`0012`, installed the
  append-only audit-event triggers from `0003`, and created
  `public.alembic_version` at `0012_privacy_fulfillment`. Its preconditions
  required all expected tables to exist, all application tables to be empty,
  and no existing Alembic baseline. Post-migration checks confirmed those
  conditions and the expected schema objects.
- Supabase migration `harden_audit_trigger_search_path`, corresponding to
  Alembic revision `0013_audit_trigger_search_path`, pinned the audit trigger
  function's `search_path` to `pg_catalog`. Staging now records that revision as
  its Alembic head.
- The `ensure_rls` event trigger remains enabled. Its `SECURITY DEFINER` helper
  has `search_path=pg_catalog`; EXECUTE was revoked from `PUBLIC`, `anon`,
  `authenticated`, and `service_role`. The event trigger continues to run.
- Post-change verification confirmed the audit update/delete and truncate
  triggers, no missing expected columns or indexes, RLS on all app tables and
  the Alembic table, no app rows, and no API-role EXECUTE permission on the RLS
  helper.
- No RLS policies are configured. The inspected `anon`, `authenticated`, and
  `service_role` table grants do not include `SELECT`, `INSERT`, `UPDATE`, or
  `DELETE`; they include `REFERENCES`, `TRIGGER`, and `TRUNCATE`. Direct
  Supabase Data API access is therefore not configured for application data.
  Authorization is implemented in FastAPI; do not add Supabase Auth policies
  without designing and reviewing that separate access path. Supabase's
  security advisor reports 16 informational RLS-enabled-without-policy
  findings, including the Alembic table.
- The performance advisor reports unused indexes. Since the tables are empty,
  this provides no workload evidence to justify removing them.
- The SQL inspection connector ran as `postgres`, which does not identify the
  database role used by a deployed API. Repository staging environment values
  do not identify an actual deployed service.

## Remaining deployment actions

1. Name the database operator. Verify the deployed API identity uses restricted
   runtime credentials separate from migration credentials.
2. Verify TLS, network restrictions, encryption and key ownership, backups and
   restore, retention, monitoring, and alert routing.
3. Verify Supabase Storage bucket permissions, scanner deployment/health, and
   external provider configuration. Keep real patient data disabled pending
   this evidence.
4. Record reviewer, date, evidence links, findings, and approval in the
   access-controlled release record. The user's ownership confirmation does not
   by itself verify deployment controls or approve handling real patient data.
