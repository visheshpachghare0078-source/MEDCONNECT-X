"""Reject audit-event updates and deletes.

Revision ID: 0003_audit_events_append_only
Revises: 0002_audit_events
Create Date: 2026-10-20
"""

from alembic import op


revision = "0003_audit_events_append_only"
down_revision = "0002_audit_events"
branch_labels = None
depends_on = None


_POSTGRES_FUNCTION = """
CREATE OR REPLACE FUNCTION prevent_audit_event_mutation()
RETURNS trigger AS $$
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
$$ LANGUAGE plpgsql;
"""


def upgrade() -> None:
    dialect = op.get_context().dialect.name
    if dialect == "postgresql":
        op.execute(_POSTGRES_FUNCTION)
        op.execute(
            """
            CREATE TRIGGER trg_audit_events_append_only
            BEFORE UPDATE OR DELETE ON audit_events
            FOR EACH ROW EXECUTE FUNCTION prevent_audit_event_mutation();
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_audit_events_reject_truncate
            BEFORE TRUNCATE ON audit_events
            FOR EACH STATEMENT EXECUTE FUNCTION prevent_audit_event_mutation();
            """
        )
    elif dialect == "sqlite":
        op.execute(
            """
            CREATE TRIGGER trg_audit_events_reject_update
            BEFORE UPDATE ON audit_events
            -- Permit only the FK's actor anonymization when a user is deleted.
            WHEN NOT (
                OLD.actor_user_id IS NOT NULL
                AND NEW.actor_user_id IS NULL
                AND NEW.id IS OLD.id
                AND NEW.action IS OLD.action
                AND NEW.resource_type IS OLD.resource_type
                AND NEW.resource_id IS OLD.resource_id
                AND NEW.occurred_at IS OLD.occurred_at
            )
            BEGIN
                SELECT RAISE(ABORT, 'audit_events are append-only');
            END;
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_audit_events_reject_delete
            BEFORE DELETE ON audit_events
            BEGIN
                SELECT RAISE(ABORT, 'audit_events are append-only');
            END;
            """
        )
    else:
        raise NotImplementedError(
            f"Append-only audit triggers are not implemented for {dialect}."
        )


def downgrade() -> None:
    dialect = op.get_context().dialect.name
    if dialect == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_audit_events_reject_truncate ON audit_events")
        op.execute("DROP TRIGGER IF EXISTS trg_audit_events_append_only ON audit_events")
        op.execute("DROP FUNCTION IF EXISTS prevent_audit_event_mutation()")
    elif dialect == "sqlite":
        op.execute("DROP TRIGGER IF EXISTS trg_audit_events_reject_update")
        op.execute("DROP TRIGGER IF EXISTS trg_audit_events_reject_delete")
    else:
        raise NotImplementedError(
            f"Append-only audit triggers are not implemented for {dialect}."
        )
