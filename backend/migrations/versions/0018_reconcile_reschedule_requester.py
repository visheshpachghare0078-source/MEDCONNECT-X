"""Reconcile the reschedule requester column repaired in staging.

Revision ID: 0018_reconcile_reschedule_requester
Revises: 0017_user_experience
"""

from alembic import op
import sqlalchemy as sa


revision = "0018_reconcile_reschedule_requester"
down_revision = "0017_user_experience"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("appointments")}
    foreign_keys = inspector.get_foreign_keys("appointments")
    named_requester_fk = next(
        (
            foreign_key
            for foreign_key in foreign_keys
            if foreign_key.get("name") == "fk_appointments_reschedule_requester"
        ),
        None,
    )
    if named_requester_fk is not None and not (
        named_requester_fk.get("constrained_columns")
        == ["reschedule_requested_by_user_id"]
        and named_requester_fk.get("referred_table") == "users"
        and named_requester_fk.get("referred_columns") == ["id"]
        and named_requester_fk.get("options", {}).get("ondelete") == "SET NULL"
    ):
        raise RuntimeError(
            "Existing reschedule requester foreign key has an unexpected definition."
        )
    has_requester_fk = named_requester_fk is not None

    with op.batch_alter_table("appointments") as batch:
        if "reschedule_requested_by_user_id" not in columns:
            batch.add_column(
                sa.Column("reschedule_requested_by_user_id", sa.String(64), nullable=True)
            )
        if not has_requester_fk:
            batch.create_foreign_key(
                "fk_appointments_reschedule_requester",
                "users",
                ["reschedule_requested_by_user_id"],
                ["id"],
                ondelete="SET NULL",
            )


def downgrade() -> None:
    # Keep the repaired nullable column and its references on downgrade. The
    # column was applied manually in staging and dropping it would erase valid
    # pending-reschedule state.
    pass
