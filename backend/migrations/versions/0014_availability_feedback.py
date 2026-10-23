"""Add doctor weekly availability and appointment feedback."""

from alembic import op
import sqlalchemy as sa

revision = "0014_availability_feedback"
down_revision = "0013_audit_trigger_search_path"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "doctor_availability",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("doctor_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("starts_at", sa.String(5), nullable=False),
        sa.Column("ends_at", sa.String(5), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="UTC"),
        sa.UniqueConstraint("doctor_id", "weekday", "starts_at", "ends_at", name="uq_doctor_availability_slot"),
    )
    op.create_index("ix_doctor_availability_doctor_weekday", "doctor_availability", ["doctor_id", "weekday"])
    op.create_table(
        "appointment_feedback",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("appointment_id", sa.String(64), sa.ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("patient_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("doctor_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("appointment_id", name="uq_appointment_feedback_appointment"),
        sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_appointment_feedback_rating"),
    )
    op.create_index("ix_appointment_feedback_doctor_id", "appointment_feedback", ["doctor_id"])


def downgrade() -> None:
    op.drop_index("ix_appointment_feedback_doctor_id", table_name="appointment_feedback")
    op.drop_table("appointment_feedback")
    op.drop_index("ix_doctor_availability_doctor_weekday", table_name="doctor_availability")
    op.drop_table("doctor_availability")
