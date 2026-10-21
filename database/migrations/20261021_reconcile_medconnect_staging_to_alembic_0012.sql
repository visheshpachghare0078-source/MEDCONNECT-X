-- One-time reconciliation of the existing MEDCONNECT-X staging schema.
-- Existing application tables are expected to be empty and the migration is
-- intentionally additive. Alembic is baselined at 0012 only after the schema
-- checks below succeed.

DO $$
DECLARE
    table_name text;
    row_count bigint;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'users', 'profiles', 'doctor_verifications', 'care_connections',
        'appointments', 'chat_messages', 'device_tokens', 'medical_records',
        'prescriptions', 'revoked_access_tokens', 'audit_events',
        'password_reset_tokens', 'rate_limit_buckets', 'privacy_requests',
        'medical_record_documents'
    ] LOOP
        IF to_regclass(format('public.%I', table_name)) IS NULL THEN
            RAISE EXCEPTION 'Expected staging table public.% is missing', table_name;
        END IF;
        EXECUTE format('SELECT count(*) FROM public.%I', table_name) INTO row_count;
        IF row_count <> 0 THEN
            RAISE EXCEPTION 'Refusing to reconcile non-empty staging table public.%', table_name;
        END IF;
    END LOOP;

    IF to_regclass('public.alembic_version') IS NOT NULL THEN
        RAISE EXCEPTION 'public.alembic_version already exists; refusing to overwrite its baseline';
    END IF;
END;
$$;

ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS auth_token_version integer NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS mfa_secret_encrypted varchar(256),
    ADD COLUMN IF NOT EXISTS mfa_last_totp_step integer,
    ADD COLUMN IF NOT EXISTS deleted_at timestamptz,
    ADD COLUMN IF NOT EXISTS anonymized_at timestamptz;

ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS bio_public boolean NOT NULL DEFAULT false;

ALTER TABLE public.privacy_requests
    ADD COLUMN IF NOT EXISTS export_completed_at timestamptz,
    ADD COLUMN IF NOT EXISTS admin_notes varchar(500);

CREATE INDEX IF NOT EXISTS ix_users_deleted_at
    ON public.users (deleted_at);
CREATE INDEX IF NOT EXISTS ix_care_connections_closed_by_user_id
    ON public.care_connections (closed_by_user_id);
CREATE INDEX IF NOT EXISTS ix_doctor_verifications_reviewed_by_user_id
    ON public.doctor_verifications (reviewed_by_user_id);
CREATE INDEX IF NOT EXISTS ix_privacy_requests_reviewer_user_id
    ON public.privacy_requests (reviewer_user_id);

CREATE OR REPLACE FUNCTION public.prevent_audit_event_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    -- Preserve events when the actor FK is nulled by ON DELETE SET NULL.
    IF TG_OP = 'UPDATE'
       AND OLD.actor_user_id IS NOT NULL
       AND NEW.actor_user_id IS NULL
       AND NEW.id IS NOT DISTINCT FROM OLD.id
       AND NEW.action IS NOT DISTINCT FROM OLD.action
       AND NEW.resource_type IS NOT DISTINCT FROM OLD.resource_type
       AND NEW.resource_id IS NOT DISTINCT FROM OLD.resource_id
       AND NEW.occurred_at IS NOT DISTINCT FROM OLD.occurred_at THEN
        RETURN NEW;
    END IF;

    RAISE EXCEPTION 'audit_events are append-only';
END;
$$;

DROP TRIGGER IF EXISTS trg_audit_events_append_only ON public.audit_events;
CREATE TRIGGER trg_audit_events_append_only
    BEFORE UPDATE OR DELETE ON public.audit_events
    FOR EACH ROW EXECUTE FUNCTION public.prevent_audit_event_mutation();

DROP TRIGGER IF EXISTS trg_audit_events_reject_truncate ON public.audit_events;
CREATE TRIGGER trg_audit_events_reject_truncate
    BEFORE TRUNCATE ON public.audit_events
    FOR EACH STATEMENT EXECUTE FUNCTION public.prevent_audit_event_mutation();

-- Event triggers continue enabling RLS on newly-created public tables. Limit
-- direct invocation of the SECURITY DEFINER helper to its owning role.
REVOKE EXECUTE ON FUNCTION public.rls_auto_enable() FROM PUBLIC, anon, authenticated, service_role;

CREATE TABLE public.alembic_version (
    version_num varchar(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);
INSERT INTO public.alembic_version (version_num)
VALUES ('0012_privacy_fulfillment');

DO $$
DECLARE
    table_name text;
    rls_enabled boolean;
    row_count bigint;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'users', 'profiles', 'doctor_verifications', 'care_connections',
        'appointments', 'chat_messages', 'device_tokens', 'medical_records',
        'prescriptions', 'revoked_access_tokens', 'audit_events',
        'password_reset_tokens', 'rate_limit_buckets', 'privacy_requests',
        'medical_record_documents', 'alembic_version'
    ] LOOP
        SELECT c.relrowsecurity INTO rls_enabled
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relname = table_name;
        IF rls_enabled IS DISTINCT FROM true THEN
            RAISE EXCEPTION 'RLS is not enabled on public.% after reconciliation', table_name;
        END IF;
        IF table_name <> 'alembic_version' THEN
            EXECUTE format('SELECT count(*) FROM public.%I', table_name) INTO row_count;
            IF row_count <> 0 THEN
                RAISE EXCEPTION 'Unexpected rows found in public.% during reconciliation', table_name;
            END IF;
        END IF;
    END LOOP;
END;
$$;
