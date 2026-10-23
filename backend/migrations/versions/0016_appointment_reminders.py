"""Persist scheduled reminders for confirmed appointments."""

from alembic import op
import sqlalchemy as sa

revision = "0016_appointment_reminders"
down_revision = "0015_visit_summary_authorship"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "appointment_reminders",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("appointment_id", sa.String(64), sa.ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("minutes_before", sa.Integer(), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("appointment_id", "user_id", "minutes_before", name="uq_appointment_reminder_recipient_lead"),
    )
    op.create_index("ix_appointment_reminders_due", "appointment_reminders", ["sent_at", "scheduled_for"])


def downgrade() -> None:
    op.drop_index("ix_appointment_reminders_due", table_name="appointment_reminders")
    op.drop_table("appointment_reminders")
