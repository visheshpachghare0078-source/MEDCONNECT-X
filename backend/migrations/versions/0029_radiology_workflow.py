"""Add radiology technician profiles, connections, X-ray submissions, and reports."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0029_radiology_workflow"
down_revision = "0028_ct_screening"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )

    op.create_table(
        "technician_profiles",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(length=64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("mobile_number", sa.String(length=32), nullable=False),
        sa.Column("qualification", sa.String(length=255), nullable=False),
        sa.Column("diagnostic_centre", sa.String(length=255), nullable=False),
        sa.Column("certification_document_key", sa.String(length=255), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("reviewer_note", sa.Text(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_technician_profiles_verification_status",
        "technician_profiles",
        ["verification_status"],
    )

    op.create_table(
        "doctor_technician_connections",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "doctor_id",
            sa.String(length=64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "technician_id",
            sa.String(length=64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("initiated_by", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_doc_tech_doctor_status",
        "doctor_technician_connections",
        ["doctor_id", "status"],
    )
    op.create_index(
        "ix_doc_tech_tech_status",
        "doctor_technician_connections",
        ["technician_id", "status"],
    )

    op.create_table(
        "radiology_case_authorizations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "doctor_id",
            sa.String(length=64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "technician_id",
            sa.String(length=64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "patient_id",
            sa.String(length=64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("scan_type", sa.String(length=64), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_rad_auth_tech_patient",
        "radiology_case_authorizations",
        ["technician_id", "patient_id"],
    )

    op.create_table(
        "radiology_submissions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "patient_id",
            sa.String(length=64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "assigned_radiologist_id",
            sa.String(length=64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "uploaded_by_user_id",
            sa.String(length=64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("upload_source", sa.String(length=32), nullable=False),
        sa.Column("scan_type", sa.String(length=64), nullable=False),
        sa.Column("scan_date", sa.Date(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("image_sha256", sa.String(length=64), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("ai_status", sa.String(length=32), nullable=False),
        sa.Column("ai_findings_json", sa.Text(), nullable=True),
        sa.Column("ai_message", sa.Text(), nullable=True),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_rad_sub_radiologist_created",
        "radiology_submissions",
        ["assigned_radiologist_id", "created_at"],
    )
    op.create_index(
        "ix_rad_sub_patient_created",
        "radiology_submissions",
        ["patient_id", "created_at"],
    )
    op.create_index(
        "ix_rad_sub_sha256",
        "radiology_submissions",
        ["image_sha256"],
    )

    op.create_table(
        "radiology_reports",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "submission_id",
            sa.String(length=64),
            sa.ForeignKey("radiology_submissions.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "radiologist_id",
            sa.String(length=64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("confirmed_findings_json", sa.Text(), nullable=True),
        sa.Column("interpretation", sa.Text(), nullable=False),
        sa.Column("comments", sa.Text(), nullable=True),
        sa.Column("is_verified", sa.Boolean(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("radiology_reports")
    op.drop_table("radiology_submissions")
    op.drop_table("radiology_case_authorizations")
    op.drop_table("doctor_technician_connections")
    op.drop_table("technician_profiles")
    op.drop_column("users", "is_active")
