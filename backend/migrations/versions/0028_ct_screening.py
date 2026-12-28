"""Add experimental CT screening studies."""

from alembic import op
import sqlalchemy as sa


revision = "0028_ct_screening"
down_revision = "0027_xray_screening"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ct_studies",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "patient_id",
            sa.String(length=64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "uploaded_by_user_id",
            sa.String(length=64),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("file_storage_key", sa.String(length=512), nullable=False, unique=True),
        sa.Column("content_type", sa.String(length=128), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("body_region", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("model_outputs", sa.JSON(), nullable=True),
        sa.Column("analysis_status", sa.String(length=32), nullable=False),
        sa.Column("quality_warning", sa.Text(), nullable=True),
        sa.Column(
            "radiologist_id",
            sa.String(length=64),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("verified_findings", sa.JSON(), nullable=True),
        sa.Column("radiologist_interpretation", sa.Text(), nullable=True),
        sa.Column("radiologist_comments", sa.Text(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "final_report_id",
            sa.String(length=64),
            sa.ForeignKey("medical_records.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("analyzed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ct_studies_patient_created", "ct_studies", ["patient_id", "created_at"])
    op.create_index("ix_ct_studies_doctor_created", "ct_studies", ["uploaded_by_user_id", "created_at"])
    op.create_index("ix_ct_studies_expiry", "ct_studies", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_ct_studies_doctor_created", table_name="ct_studies")
    op.drop_index("ix_ct_studies_patient_created", table_name="ct_studies")
    op.drop_index("ix_ct_studies_expiry", table_name="ct_studies")
    op.drop_table("ct_studies")
