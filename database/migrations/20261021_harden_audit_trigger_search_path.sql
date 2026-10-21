-- Apply the equivalent of Alembic revision 0013 to the reconciled staging DB.
CREATE OR REPLACE FUNCTION public.prevent_audit_event_mutation()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog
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

DO $$
BEGIN
    IF (SELECT version_num FROM public.alembic_version) <> '0012_privacy_fulfillment' THEN
        RAISE EXCEPTION 'Expected Alembic baseline 0012_privacy_fulfillment before 0013';
    END IF;
    UPDATE public.alembic_version
       SET version_num = '0013_audit_trigger_search_path';
END;
$$;
