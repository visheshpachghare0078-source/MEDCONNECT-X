"""Add daily medication reminder fields and prescription_reminders table."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0030_prescription_reminders"
down_revision = "0029_radiology_workflow"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    rx_cols = {col["name"] for col in inspector.get_columns("prescriptions")}
    if "duration_days" not in rx_cols:
        op.add_column("prescriptions", sa.Column("duration_days", sa.Integer(), nullable=True))
    if "reminder_time" not in rx_cols:
        op.add_column("prescriptions", sa.Column("reminder_time", sa.String(length=5), nullable=True))
    if "reminder_timezone" not in rx_cols:
        op.add_column(
            "prescriptions", sa.Column("reminder_timezone", sa.String(length=64), nullable=True)
        )

    existing_tables = set(inspector.get_table_names())
    if "prescription_reminders" not in existing_tables:
        op.create_table(
            "prescription_reminders",
            sa.Column("id", sa.String(length=64), primary_key=True),
            sa.Column(
                "prescription_id",
                sa.String(length=64),
                sa.ForeignKey("prescriptions.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "patient_id",
                sa.String(length=64),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("medication_name", sa.String(length=160), nullable=False),
            sa.Column("dosage", sa.String(length=120), nullable=False),
            sa.Column("reminder_date", sa.Date(), nullable=False),
            sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
            sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint(
                "prescription_id", "reminder_date", name="uq_prescription_reminder_day"
            ),
        )
    existing_idx = {idx["name"] for idx in sa.inspect(bind).get_indexes("prescription_reminders")}
    if "ix_prescription_reminders_due" not in existing_idx:
        op.create_index(
            "ix_prescription_reminders_due",
            "prescription_reminders",
            ["sent_at", "scheduled_for"],
        )
    if "ix_prescription_reminders_patient_id" not in existing_idx:
        op.create_index(
            "ix_prescription_reminders_patient_id",
            "prescription_reminders",
            ["patient_id"],
        )


def downgrade() -> None:
    op.drop_index("ix_prescription_reminders_patient_id", table_name="prescription_reminders")
    op.drop_index("ix_prescription_reminders_due", table_name="prescription_reminders")
    op.drop_table("prescription_reminders")
    op.drop_column("prescriptions", "reminder_timezone")
    op.drop_column("prescriptions", "reminder_time")
    op.drop_column("prescriptions", "duration_days")
