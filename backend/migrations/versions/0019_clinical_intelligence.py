"""Add clinical intelligence, vitals, summaries, and alerts tables.

Revision ID: 0019_clinical_intelligence
Revises: 0018_reconcile_reschedule_requester
"""

from alembic import op
import sqlalchemy as sa


revision = "0019_clinical_intelligence"
down_revision = "0018_reconcile_reschedule_requester"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Patient Vitals Table
    op.create_table(
        "patient_vitals",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("patient_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("vital_type", sa.String(64), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(32), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_abnormal", sa.Boolean(), default=False, nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_patient_vitals_patient_recorded",
        "patient_vitals",
        ["patient_id", "recorded_at"],
    )

    # 2. Clinical Summaries Table
    op.create_table(
        "clinical_summaries",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("patient_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("doctor_id", sa.String(64), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("appointment_id", sa.String(64), sa.ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("chief_complaint", sa.String(255), nullable=False),
        sa.Column("symptoms_json", sa.Text(), nullable=False),
        sa.Column("medical_history_summary", sa.Text(), nullable=True),
        sa.Column("assessment", sa.Text(), nullable=True),
        sa.Column("plan", sa.Text(), nullable=True),
        sa.Column("missing_information", sa.Text(), nullable=True),
        sa.Column("is_doctor_approved", sa.Boolean(), default=False, nullable=False),
        sa.Column("doctor_notes", sa.Text(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_clinical_summaries_patient",
        "clinical_summaries",
        ["patient_id", "created_at"],
    )
    op.create_index(
        "ix_clinical_summaries_doctor",
        "clinical_summaries",
        ["doctor_id", "created_at"],
    )

    # 3. Clinical Alerts Table
    op.create_table(
        "clinical_alerts",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("patient_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("alert_type", sa.String(64), nullable=False),
        sa.Column("severity", sa.String(32), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("supporting_data_json", sa.Text(), nullable=True),
        sa.Column("acknowledged_by_user_id", sa.String(64), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_clinical_alerts_patient_severity",
        "clinical_alerts",
        ["patient_id", "severity", "created_at"],
    )


def downgrade() -> None:
    op.drop_table("clinical_alerts")
    op.drop_table("clinical_summaries")
    op.drop_table("patient_vitals")
