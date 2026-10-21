"""Pin the audit trigger function search path.

Revision ID: 0013_audit_trigger_search_path
Revises: 0012_privacy_fulfillment
Create Date: 2026-10-21
"""

from alembic import op


revision = "0013_audit_trigger_search_path"
down_revision = "0012_privacy_fulfillment"
branch_labels = None
depends_on = None


_FUNCTION = """
CREATE OR REPLACE FUNCTION public.prevent_audit_event_mutation()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog
AS $$
BEGIN
    -- Preserve the event if the referenced user is deleted via ON DELETE SET NULL.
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
"""


def upgrade() -> None:
    dialect = op.get_context().dialect.name
    if dialect == "postgresql":
        op.execute(_FUNCTION)


def downgrade() -> None:
    dialect = op.get_context().dialect.name
    if dialect == "postgresql":
        op.execute(
            "ALTER FUNCTION public.prevent_audit_event_mutation() RESET search_path"
        )

